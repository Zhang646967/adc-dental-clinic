"""Regress the patient overview against PostgreSQL-backed role and billing facts."""

from datetime import timedelta
from decimal import Decimal

from django.test import TransactionTestCase, override_settings
from django.urls import reverse

from care.corrections import request_line_correction, review_correction
from care.models import Invoice
from clinical.plan_models import PerformedProcedure, PlanDraft, PlanVersion
from finance.cash_models import CashEntry
from scheduling.models import Visit
from tests.test_medical_proxy_preflight import MedicalFixture
from tests.test_patient_visit_review import VisitReviewFixture
from tests.test_treatment_continuity import PlanFixture
from tests.workspace_client import WorkspaceClient


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class PatientMilestonesTests(PlanFixture, TransactionTestCase):
    def test_completed_and_unreviewed_steps_keep_unknown_and_alternative_estimates_separate(self):
        self.setup_plan()
        plan = self.new_plan()
        fields = PlanDraft.objects.get(plan=plan).payload['steps'][0]
        fields = {key: value for key, value in fields.items() if key != 'step_key'}
        self.command(plan, 'ADD_STEP', **dict(fields, estimated_unit_price=None, alternative_group='ALT'))
        self.command(plan, 'ADD_STEP', **dict(fields, estimated_unit_price='300.00', alternative_group='ALT'))
        version = self.publish_plan(plan)
        step = version.steps.get(sequence=1)
        self.decision(step)
        self.actual(step)
        client = WorkspaceClient()
        client.force_login(self.patient_user)
        before = (PlanVersion.objects.count(), PerformedProcedure.objects.count(), Invoice.objects.count())
        with self.settings(ADC_READ_ONLY=True):
            detail = client.get(reverse('portal_plan', args=[plan.pk]))
        self.assertContains(detail, '待本人核对')
        self.assertContains(detail, '互斥替代方案不直接相加')
        self.assertContains(detail, '¥100.00')
        self.assertEqual(detail.context['estimate']['known_subtotal'], '100.00')
        self.assertEqual(detail.context['milestones'],
                         {'total': 3, 'completed': 1, 'pending': 2, 'cost_pending': 1, 'has_known_base': True})
        self.assertNotContains(detail, 'data-patient-proxy')
        self.assertEqual(before, (PlanVersion.objects.count(), PerformedProcedure.objects.count(), Invoice.objects.count()))

    def test_an_entirely_unpriced_plan_does_not_present_a_zero_estimate(self):
        self.setup_plan()
        plan = self.new_plan(estimated_unit_price=None)
        self.publish_plan(plan)
        client = WorkspaceClient()
        client.force_login(self.patient_user)
        detail = client.get(reverse('portal_plan', args=[plan.pk]))
        self.assertContains(detail, '暂无已知金额')
        self.assertNotContains(detail, '¥0.00')


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class PatientProxyBannerTests(MedicalFixture, TransactionTestCase):
    def test_medical_proxy_sees_scoped_progress_without_a_whole_plan_estimate(self):
        self.setup_medical()
        case = self.approved_proxy()
        client = WorkspaceClient()
        client.force_login(self.delegate)
        chosen = client.post(reverse('mini_subject_select'), {'subject': f'medical:{case.pk}'},
                             HTTP_X_ADC_WORKSPACE=client.current_token())
        self.assertEqual(chosen.status_code, 200)
        detail = client.get(reverse('portal_plan', args=[self.plan.pk]))
        self.assertContains(detail, 'data-patient-proxy')
        self.assertContains(detail, self.v.patient.name)
        self.assertContains(detail, '医疗代理 · 仅限指定医疗事项')
        self.assertContains(detail, '授权步骤进度')
        self.assertNotContains(detail, '已知估算合计')
        self.assertNotContains(detail, 'PRIVATE_PLAN_SUMMARY')
        self.assertEqual(detail.context['milestones']['total'], 1)
        session = client.get(reverse('mini_session')).json()['data']
        self.assertTrue(session['medical'])
        self.assertTrue(session['delegated'])
        self.assertEqual(session['patient_name'], self.v.patient.name)


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class PatientVisitExperienceTests(VisitReviewFixture, TransactionTestCase):
    def setUp(self):
        self.setup_visit_review()
        self.book_and_arrive()

    def test_appointment_delegate_sees_the_current_identity_and_never_sees_clinical_or_money_cards(self):
        invoice, _ = self.complete_case()
        delegate, _, grant = self.create_delegate()
        other_visit = self.booking(start=self.t + timedelta(hours=2))
        client = self.web_client(delegate)
        chosen = client.post(reverse('portal_subjects'), {'subject': f'grant:{grant.pk}'})
        self.assertEqual(chosen.status_code, 302, chosen.content)
        page = client.get(reverse('portal_visit', args=[self.v.pk]))
        self.assertContains(page, '预约代办 · 仅限授权门店预约')
        self.assertContains(page, '切换就诊人')
        self.assertContains(page, self.p1.name)
        self.assertNotContains(page, 'data-patient-guidance')
        self.assertNotContains(page, 'data-patient-amounts')
        self.assertNotContains(page, invoice.invoice_no)
        self.assertNotContains(client.get(reverse('portal_visit', args=[other_visit.pk])),
                               'data-patient-guidance')
        self.assertEqual(client.get(reverse('portal_invoice', args=[invoice.pk])).status_code, 403)
        self.assertEqual(client.get(reverse('portal_plans')).status_code, 403)

    def test_preparation_departure_and_bill_display_use_the_existing_published_facts(self):
        upcoming = self.booking(start=self.t + timedelta(hours=2))
        preparation = self.web.get(reverse('portal_visit', args=[upcoming.pk]))
        self.assertContains(preparation, '到诊前准备')
        invoice, _ = self.complete_case()
        self.record_cash(invoice, amount='40.00')
        invoice_url = reverse('portal_invoice', args=[invoice.pk])
        before = (Visit.objects.count(), Invoice.objects.count(), CashEntry.objects.count())
        with self.settings(ADC_READ_ONLY=True):
            departure = self.web.get(reverse('portal_visit', args=[self.v.pk]))
            bill = self.web.get(invoice_url)
        for page in (departure, bill):
            self.assertContains(page, '本版应收金额')
            self.assertContains(page,
                '<div><dt>已确认实收（扣除已退）</dt><dd class="num-cell">¥40.00</dd></div>', html=True)
            self.assertContains(page,
                '<div><dt>已抵扣预收款</dt><dd class="num-cell">¥0.00</dd></div>', html=True)
            self.assertContains(page, '¥60.00')
        self.assertContains(departure, '离院后注意事项')
        self.assertContains(departure, '具体用药与术后注意事项请以接诊医师当面医嘱和书面告知为准')
        self.assertEqual(before, (Visit.objects.count(), Invoice.objects.count(), CashEntry.objects.count()))

        self.v.refresh_from_db()
        request = request_line_correction(actor=self.doc, visit_id=self.v.pk, expected_version=self.v.lock_version,
            line_id=invoice.current_record_version.treatment_lines.get().pk, quantity=Decimal('1'),
            unit_price=Decimal('80.00'), reason='合成明细更正')
        review_correction(actor=self.finance, request_id=request.pk, decision='approve', reason='独立核对')
        history = self.web.get(invoice_url, {'revision': 1})
        self.assertContains(history, '本版应收金额')
        self.assertContains(history, '¥100.00')
        self.assertContains(history, '余额对应当前第2版账单')
        self.assertNotContains(history, '已确认实收（扣除已退）')

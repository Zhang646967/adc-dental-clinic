"""Patient home read-only rendering through the real account and subject gates."""
from datetime import timedelta

from django.test import TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserAccount
from clinical.consent_models import ConsentEvent
from clinical.examination_models import ExaminationNotice
from clinical.plan_models import PlanDecision
from scheduling.models import AvailabilitySlot, Visit
from scheduling.resources import current_plan
from tests.test_business_worklists import BusinessFixture
from tests.test_examination_reports import BODY1, ExaminationFixture
from tests.test_medical_proxy_preflight import MedicalFixture
from tests.test_patient_visit_review import VisitReviewFixture
from tests.workspace_client import WorkspaceClient


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class PatientHomeGuiTests(VisitReviewFixture, TransactionTestCase):
    def setUp(self):
        self.setup_visit_review()

    def test_no_visit_offers_a_booking_and_has_no_alert_panel(self):
        page = self.web.get(reverse('portal_home'))
        self.assertContains(page, '<h2 id="patient-next-action">预约口腔诊疗</h2>', html=True)
        self.assertContains(page, reverse('public_services'))
        self.assertContains(page, '账单与预存')
        self.assertContains(page, '检查报告')
        self.assertNotContains(page, 'id="patient-home-attention"')
        self.assertEqual(Visit.objects.count(), 0)

    def test_nearest_appointment_shows_retained_facts_and_typed_actions(self):
        nearest = self.booking()
        later = self.booking(start=self.t + timedelta(hours=2))
        page = self.web.get(reverse('portal_home'))
        self.assertContains(page, '<h2 id="patient-next-action">下一次就诊</h2>', html=True)
        for value in (nearest.public_contact['name'], nearest.dentist.name, current_plan(nearest).snapshot['service']['name'],
                      timezone.localtime(nearest.scheduled_start).strftime('%m月%d日 %H:%M'),
                      reverse('portal_visit', args=[nearest.pk]), reverse('portal_reschedule', args=[nearest.pk])):
            self.assertContains(page, value)
        self.assertNotContains(page, reverse('portal_visit', args=[later.pk]))
        self.assertNotContains(page, 'id="patient-home-attention"')
        self.assertEqual(Visit.objects.count(), 2)

    def test_read_only_appointment_has_details_without_change_link(self):
        visit = self.booking()
        with self.settings(ADC_READ_ONLY=True):
            page = self.web.get(reverse('portal_home'))
        self.assertContains(page, reverse('portal_visit', args=[visit.pk]))
        self.assertNotContains(page, reverse('portal_reschedule', args=[visit.pk]))

    def test_appointment_delegate_sees_only_the_granted_clinic_and_no_private_cards(self):
        local = self.booking()
        start = self.t - timedelta(hours=1)
        alternate_slot = AvailabilitySlot.objects.create(
            clinic=self.b, dentist=self.d2, starts_at=start, ends_at=self.t)
        foreign = Visit.objects.create(clinic=self.b, dentist=self.d2, patient=self.p1, availability_slot=alternate_slot,
            scheduled_start=start, scheduled_end=self.t - timedelta(minutes=30))
        delegate, _, grant = self.create_delegate()
        browser = self.web_client(delegate)
        self.assertEqual(browser.post(reverse('portal_subjects'), {'subject': f'grant:{grant.pk}'}).status_code, 302)
        page = browser.get(reverse('portal_home'))
        self.assertContains(page, reverse('portal_visit', args=[local.pk]))
        for forbidden in (reverse('portal_visit', args=[foreign.pk]), self.b.name, reverse('portal_billing'),
                          reverse('portal_funds'), reverse('portal_report_notices'), reverse('portal_plans')):
            self.assertNotContains(page, forbidden)

    def test_unlinked_account_cannot_see_another_patients_appointment(self):
        visit = self.booking()
        account = UserAccount.objects.create_user(username='unlinked_home_account')
        browser = self.web_client(account)
        response = browser.get(reverse('portal_home'))
        self.assertIn(response.status_code, (302, 403))
        self.assertNotIn(reverse('portal_visit', args=[visit.pk]).encode(), response.content)


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class PatientHomeReportGuiTests(ExaminationFixture, TransactionTestCase):
    def setUp(self):
        self.setup_examinations()

    def test_unread_report_renders_without_publishing_body_or_marking_as_read(self):
        order = self.open_order()
        self.execute(order)
        self.publish(order)
        notice = ExaminationNotice.objects.get(event__order=order)

        page = self.web.get(reverse('portal_home'))
        self.assertContains(page, 'id="patient-home-attention"')
        self.assertContains(page, '检查报告提醒')
        self.assertContains(page, '1 条未读提醒')
        self.assertContains(page, reverse('portal_report_notices'))
        self.assertNotContains(page, BODY1)
        notice.refresh_from_db()
        self.assertIsNone(notice.read_at)

        other = self.web_client(self.create_other())
        self.assertNotContains(other.get(reverse('portal_home')), 'id="patient-home-attention"')
        self.assertEqual(self.web.post(reverse('portal_report_notice_read', args=[notice.pk])).status_code, 302)
        self.assertNotContains(self.web.get(reverse('portal_home')), 'id="patient-home-attention"')


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class PatientHomeTreatmentGuiTests(MedicalFixture, TransactionTestCase):
    def setUp(self):
        self.setup_medical()
        self.web = WorkspaceClient()
        self.web.force_login(self.patient_user)

    def test_only_pending_current_plan_and_own_consent_create_attention(self):
        url = reverse('portal_home')
        plan_url = reverse('portal_plan', args=[self.plan.pk])
        consent_url = reverse('portal_consent', args=[self.step.pk])
        plan = self.web.get(url)
        self.assertContains(plan, '治疗方案待核对')
        self.assertContains(plan, plan_url)
        self.assertNotContains(plan, consent_url)
        self.assertEqual(self.web.get(plan_url).status_code, 200)
        self.assertFalse(PlanDecision.objects.exists())

        self.decision(self.step)
        self.medical('PUBLISH', actor=self.doc, identity_reference='SYNTHETIC-SELF-QUALIFIED', self_qualified=True)
        page = self.web.get(url)
        self.assertContains(page, '医疗告知待核对')
        self.assertContains(page, consent_url)
        self.assertNotContains(page, '治疗方案待核对')
        self.assertEqual(self.web.get(consent_url).status_code, 200)
        self.assertEqual(list(ConsentEvent.objects.values_list('action', flat=True)), ['PUBLISHED'])

        self.medical('AGREED', actor=self.patient_user)
        self.assertNotContains(self.web.get(url), 'id="patient-home-attention"')

    def test_medical_only_subject_retains_the_separate_authorization_home(self):
        case = self.approved_proxy()
        browser = WorkspaceClient()
        browser.force_login(self.delegate)
        selected = browser.post(reverse('portal_subjects'), {'subject': f'medical:{case.pk}'})
        self.assertEqual(selected.status_code, 302)
        response = browser.get(reverse('portal_home'))
        self.assertRedirects(response, reverse('portal_medical_authorizations'), fetch_redirect_response=False)


class PatientHomeOfferGuiTests(BusinessFixture, TransactionTestCase):
    def setUp(self):
        self.setup_business()

    def test_appointment_remains_primary_when_a_live_waitlist_offer_exists(self):
        _, _, offer = self.offered()
        start = offer.ends_at + timedelta(minutes=30)
        booked = Visit.objects.create(patient=self.p1, clinic=offer.slot.clinic, dentist=offer.slot.dentist,
            availability_slot=offer.slot, scheduled_start=start, scheduled_end=start + timedelta(minutes=30))
        self.login(self.pa, 'PATIENT')
        page = self.c.get(reverse('portal_home'))
        self.assertContains(page, '<h2 id="patient-next-action">下一次就诊</h2>', html=True)
        self.assertContains(page, reverse('portal_visit', args=[booked.pk]))
        self.assertContains(page, '有 1 条邀约等待你确认')
        self.assertContains(page, reverse('wait_offer', args=[offer.pk]))
        offer.refresh_from_db()
        self.assertEqual(offer.state, 'PENDING')
        self.assertEqual(Visit.objects.count(), 1)

"""Real PostgreSQL admission through the scope and clinic activation boundaries."""
from datetime import timedelta
from decimal import Decimal
from io import StringIO
from uuid import uuid4

from django.core.exceptions import PermissionDenied
from django.core import signing
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.http import Http404
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import RoleAssignment, UserAccount
from adc_core.proposals import proposal
from adc_core.rules import RuleError
from care.services import complete_visit, review_allergies
from clinical import dispensing, encounters, prescriptions
from clinical.prescription_models import PrescriptionCatalogueItem, PrescriptionDuty
from clinical.prescription_payload import catalogue_for
from insurance import services as insurance
from insurance.settlement_models import SettlementRequest
from insurance.settlement_source import quote_source
from registry import module_activation as activation
from registry.models import ClinicModuleActivation
from scheduling.models import AvailabilitySlot, Visit
from supplies import nursing, stock
from supplies.models import NursingDuty, StockItem
from tests.test_clinical_authority import AuthorityFixture
from tests.test_insurance_preparation import InsuranceFixtureMixin
from tests.test_insurance_settlement import SettlementFixture
from tests.workspace_client import WorkspaceClient
from workspaces.context import SESSION_KEY, authorized_clinics, token_for
from workspaces.models import WorkspaceContext


class ApprovalFixture:
    review_password = 'isolated-activation-review-password'

    def add_activation_reviewer(self):
        reviewer = UserAccount.objects.create_user(username='activation_reviewer', password=self.review_password)
        RoleAssignment.objects.create(user=reviewer, role='MANAGER', scope_kind='CLINIC', clinic=self.a)
        reviewer._adc_workspace = WorkspaceContext.objects.create(user=reviewer, role='MANAGER', clinic=self.a)
        return reviewer

    def request_module(self, module, mode='PRODUCTION'):
        data = activation.prepare_activation_request(actor=self.manager, module_code=module, operating_mode=mode,
                                                     reason='核对隔离验收门店的能力启停依据')
        return activation.confirm_activation_request(actor=self.manager, proposal_token=data['proposal_token'],
                                                      operator_password='test-only-pass-789', confirmed=True)[0]

    def decide_module(self, request, decision='approve'):
        data = activation.prepare_activation_review(actor=self.operator, request_id=request.pk, decision=decision)
        return activation.confirm_activation_review(actor=self.operator, proposal_token=data['proposal_token'],
                                                     operator_password=self.review_password, confirmed=True)

    def enable(self, module):
        row, replay = self.decide_module(self.request_module(module))
        self.assertFalse(replay)
        self.assertEqual(row.state, 'APPROVED')
        self.assertTrue(activation.module_enabled(self.a.pk, module))
        self.assertFalse(activation.module_enabled(self.b.pk, module))


@override_settings(ADC_CLINICAL_SYNTHETIC=False, ADC_READ_ONLY=False, ADC_PRESCRIPTION_REHEARSAL=True,
                   ADC_DISPENSING_REHEARSAL=True, ADC_STOCK_REHEARSAL=True)
class ClinicModuleActivationTests(ApprovalFixture, AuthorityFixture, TransactionTestCase):
    def setUp(self):
        self.setup_authority()
        self.operator = self.add_activation_reviewer()
        self.pharmacist = UserAccount.objects.create_user(username='activation_pharmacist')
        self.nurse = UserAccount.objects.create_user(username='activation_nurse')
        now = timezone.now()
        for clinic in (self.a, self.b):
            RoleAssignment.objects.create(user=self.pharmacist, role='PHARMACIST', scope_kind='CLINIC', clinic=clinic)
            RoleAssignment.objects.create(user=self.nurse, role='NURSE', scope_kind='CLINIC', clinic=clinic)
            term = dict(clinic=clinic, valid_from=now - timedelta(days=1), valid_until=now + timedelta(days=30),
                        reference='ISOLATED-VERIFIED-DUTY')
            for kind in ['REVIEW', 'DISPENSE']:
                PrescriptionDuty.objects.create(user=self.pharmacist, kind=kind, **term)
            NursingDuty.objects.create(user=self.nurse, kind='EXECUTE', **term)
        self.ctx(self.pharmacist, 'PHARMACIST', self.a)
        self.ctx(self.nurse, 'NURSE', self.a)

    def test_formal_without_activation_rejects_every_business_and_role_entry(self):
        doctor = WorkspaceClient()
        doctor.force_login(self.doc)
        visit = self.checked_visit()
        self.assertEqual(doctor.get(reverse('prescription_visit', args=[visit.pk])).status_code, 404)
        manager = WorkspaceClient()
        manager.force_login(self.manager)
        self.assertEqual(manager.get(reverse('stock_queue')).status_code, 404)
        self.assertEqual(manager.get(reverse('insurance_home')).status_code, 403)
        for user, role in [(self.pharmacist, 'PHARMACIST'), (self.nurse, 'NURSE')]:
            self.assertFalse(authorized_clinics(user, role).exists())
            client = Client()
            client.force_login(user)
            client.get(reverse('select_role'))
            context = WorkspaceContext.objects.get(pk=client.session[SESSION_KEY])
            self.assertEqual(client.post(reverse('activate_role'), dict(role=role,
                workspace_token=token_for(context))).status_code, 403)
        with self.assertRaises(Http404):
            dispensing.dispenser(self.pharmacist, self.a.pk)
        self.assertFalse(any(activation.any_clinic_module_enabled(code) for code in activation.ModuleCode.values))

    def test_independent_review_and_database_constraint_reject_same_person(self):
        request = self.request_module('PRESCRIPTION')
        self.assertFalse(activation.module_enabled(self.a.pk, 'PRESCRIPTION'))
        with self.assertRaises(PermissionDenied):
            activation.prepare_activation_review(actor=self.manager, request_id=request.pk, decision='approve')
        peer = activation.prepare_activation_review(actor=self.operator, request_id=request.pk, decision='approve')
        data = signing.loads(peer['proposal_token'], salt=activation.REVIEW_CONTRACT)['data']
        token = proposal(self.manager, activation.REVIEW_CONTRACT, activation.ROLES, data)
        with self.assertRaises(PermissionDenied):
            activation.confirm_activation_review(actor=self.manager, proposal_token=token,
                                                 operator_password='test-only-pass-789', confirmed=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ClinicModuleActivation.objects.create(clinic=self.a, module_code='PRESCRIPTION', operating_mode='PRODUCTION',
                requested_by=self.manager, reviewed_by=self.manager, reason='验证数据库拒绝自审', operation_id=uuid4())
        row, _ = self.decide_module(request)
        self.assertEqual(row.reviewed_by_id, self.operator.pk)
        self.assertEqual(ClinicModuleActivation.objects.get(clinic=self.a, module_code='PRESCRIPTION').operating_revision, 1)

    def test_dependency_rejects_enable_or_disable_in_the_wrong_order(self):
        dispensing_request = self.request_module('DISPENSING')
        with self.assertRaisesMessage(RuleError, '先正式启用本店开方与审方'):
            self.decide_module(dispensing_request)
        dispensing_request.refresh_from_db()
        self.assertEqual(dispensing_request.state, 'PENDING')
        self.decide_module(dispensing_request, 'reject')
        self.enable('PRESCRIPTION')
        self.enable('DISPENSING')
        request = self.request_module('PRESCRIPTION', 'DISABLED')
        with self.assertRaisesMessage(RuleError, '先办理该能力的停用'):
            self.decide_module(request)
        self.assertTrue(activation.module_enabled(self.a.pk, 'PRESCRIPTION'))
        self.decide_module(self.request_module('DISPENSING', 'DISABLED'))
        self.decide_module(request)
        self.assertFalse(activation.module_enabled(self.a.pk, 'PRESCRIPTION'))
        self.assertEqual(ClinicModuleActivation.objects.get(clinic=self.a, module_code='PRESCRIPTION').operating_revision, 2)

    def prepare_visit_record(self, visit):
        head, _ = encounters.start_encounter(actor=self.doc, visit_id=visit.pk,
            expected_visit_version=visit.lock_version, operation_id=uuid4())
        encounters.change_draft(actor=self.doc, visit_id=visit.pk, expected_revision=head.revision,
            operation_id=uuid4(), action='NOTES', fields=dict(
                chief_complaint='隔离验收主诉', examination='经核对检查记录', history_review='UNAVAILABLE',
                history_id=None, history_discrepancy='', history_assessment='面谈依据待核对', dentition='PERMANENT',
                observed_at=timezone.now().isoformat(),
            ))
        preview = encounters.prepare_record(actor=self.doc, visit_id=visit.pk)
        encounters.confirm_record(actor=self.doc, proposal_token=preview['proposal_token'], confirmed=True)
        visit.refresh_from_db()
        review_allergies(actor=self.doc, visit_id=visit.pk, expected_version=visit.lock_version,
                         patient_version=visit.patient.allergy_info_version, status='NO_KNOWN', allergy_ids=())
        visit.refresh_from_db()
        return prescriptions.current_record(visit)

    def test_formal_site_executes_pharmacy_and_nursing_and_other_site_stays_closed(self):
        self.authorize(source_kind='DOCUMENT', source_reference='ISOLATED-DOCUMENT', issuer='隔离验收资料')
        visit = self.checked_visit()
        record = self.prepare_visit_record(visit)
        now = timezone.now()
        PrescriptionDuty.objects.create(user=self.doc, clinic=self.a, kind='PRESCRIBE', reference='ISOLATED-SITE-RX',
            valid_from=now - timedelta(days=1), valid_until=now + timedelta(days=30))
        item = PrescriptionCatalogueItem.objects.create(clinic=self.a, code='ISOLATED-SITE', name='隔离核验目录',
            strength='核验规格', route='ORAL', dose_unit='份', quantity_unit='份', rehearsal_unit_price='5.00')
        PrescriptionCatalogueItem.objects.create(clinic=self.a, code='C41-SIM-FIXTURE', name='历史演练条目',
            strength='演练规格', route='ORAL', dose_unit='份', quantity_unit='份')
        self.assertEqual(list(catalogue_for(self.a.pk).values_list('pk', flat=True)), [item.pk])
        isolated = StockItem.objects.create(clinic=self.a, kind='DRUG', code='ISOLATED-SITE', name=item.name,
                                            unit=item.quantity_unit, prescription_item=item)
        self.enable('PRESCRIPTION')
        _, token = prescriptions.prepare_submit(self.doc, visit, record.pk, None, '隔离验收开方记录',
            [dict(item_id=item.pk, dose='1', frequency=1, days=1, quantity=1)])
        version, _ = prescriptions.confirm(self.doc, token, True)
        self.assertEqual(dispensing.completion_blocker(visit), '处方仍待审方或撤回，请先处理处方。')
        self.assertEqual(self.authorized(self.pharmacist, 'PHARMACIST'), [self.a.pk])
        with self.assertRaises(Http404):
            dispensing.dispenser(self.pharmacist, self.a.pk)
        _, token = prescriptions.prepare_decision(self.pharmacist, version, 'APPROVED', '核对隔离资料后独立通过')
        prescriptions.confirm(self.pharmacist, token, True)
        self.assertEqual(dispensing.completion_blocker(visit), '')
        self.enable('DISPENSING')
        self.enable('SUPPLIES_NURSING')
        self.enable('INSURANCE_ESTIMATION')
        _, token = stock.prepare(self.pharmacist, 'RECEIPT', dict(item=isolated.pk, code='RECEIPT-1', quantity=2,
            expires_on=(timezone.localdate() + timedelta(days=30)).isoformat(), reference='ISOLATED-DOCUMENT',
            reason='核对到货凭据并登记实际数量'))
        movement, _ = stock.confirm(self.pharmacist, token, True)
        _, token = dispensing.prepare(self.pharmacist, version.prescription, 'QUOTE', '核对本店单价')
        quote, _ = dispensing.confirm(self.pharmacist, token, True)
        _, token = dispensing.prepare(self.pharmacist, version.prescription, 'ISSUE', '核对实际发出量',
                                      line_id=quote.lines.get().pk, lot_id=movement.lot_id, quantity=1)
        issue, _ = dispensing.confirm(self.pharmacist, token, True)
        self.assertTrue(issue.requires_batch)
        self.assertEqual(self.authorized(self.nurse, 'NURSE'), [self.a.pk])
        _, token = nursing.prepare(self.nurse, visit, 'ESCALATE', dict(observed_at=timezone.now().isoformat(),
                                    reason='记录核验交接'))
        nursing.confirm(self.nurse, token, True)
        self.assertEqual(dispensing.completion_blocker(visit), '')
        visit.refresh_from_db()
        invoice = complete_visit(actor=self.doc, visit_id=visit.pk, expected_version=visit.lock_version,
                                 outcome='PHARMACY_ONLY', reason='确认隔离验收归账')
        self.assertEqual(invoice.current_record_version.total_amount, Decimal('5.00'))

        for user in (self.pharmacist, self.nurse):
            client = WorkspaceClient()
            client.force_login(user)
            self.assertEqual(client.post(reverse('activate_clinic'), {'clinic': self.b.pk}).status_code, 403)
        frontdesk = WorkspaceClient()
        frontdesk.force_login(self.front)
        self.assertEqual(frontdesk.get(reverse('insurance_home')).status_code, 200)
        self.assertEqual(frontdesk.post(reverse('activate_clinic'), {'clinic': self.b.pk}).status_code, 302)
        self.assertEqual(frontdesk.get(reverse('insurance_home')).status_code, 403)
        foreign_visit = self.rehearsal_pending_visit_at_b()
        self.assertEqual(dispensing.completion_blocker(foreign_visit), '')
        doctor = WorkspaceClient()
        doctor.force_login(self.doc)
        self.assertEqual(doctor.get(reverse('prescription_visit', args=[foreign_visit.pk])).status_code, 404)

    def rehearsal_pending_visit_at_b(self):
        with override_settings(ADC_CLINICAL_SYNTHETIC=True):
            RoleAssignment.objects.create(user=self.manager, role='MANAGER', scope_kind='CLINIC', clinic=self.b)
            self.ctx(self.manager, 'MANAGER', self.b)
            self.ctx(self.front, 'FRONT_DESK', self.b)
            self.authorize(service=None)
            start = self.t + timedelta(days=1)
            spot = AvailabilitySlot.objects.create(clinic=self.b, dentist=self.d1, starts_at=start,
                                                   ends_at=start + timedelta(hours=2))
            visit = self.book(patient_no=self.p2.patient_no, slot_id=spot.pk, start=start,
                              end=start + timedelta(minutes=30))
            Visit.objects.filter(pk=visit.pk).update(status='CHECKED_IN', attended=True,
                                                    attended_at=timezone.now() - timedelta(minutes=2))
            visit.refresh_from_db()
            record = self.prepare_visit_record(visit)
            call_command('configure_prescription_rehearsal', '--synthetic-only', '--operator', self.tech.username,
                '--clinic', self.b.clinic_code, 'provision', '--prescriber', self.doc.username,
                '--pharmacist', self.pharmacist.username, stdout=StringIO())
            item = PrescriptionCatalogueItem.objects.get(clinic=self.b, code='C41-SIM-A')
            _, token = prescriptions.prepare_submit(self.doc, visit, record.pk, None, '保留既有演练待审记录',
                [dict(item_id=item.pk, dose='1', frequency=1, days=1, quantity=1)])
            version, _ = prescriptions.confirm(self.doc, token, True)
            self.assertEqual(version.state, 'PENDING')
            self.assertTrue(dispensing.completion_blocker(visit))
            return visit

    @staticmethod
    def authorized(user, role):
        return list(authorized_clinics(user, role).values_list('pk', flat=True))

    def test_rehearsal_seed_refuses_formal_installation_and_production_module_in_synthetic_mode(self):
        args = ('--synthetic-only', '--operator', self.tech.username, '--clinic', self.a.clinic_code,
                'provision', '--prescriber', self.doc.username, '--pharmacist', self.pharmacist.username)
        with self.assertRaises(CommandError):
            call_command('configure_prescription_rehearsal', *args, stdout=StringIO())
        self.enable('PRESCRIPTION')
        self.enable('SUPPLIES_NURSING')
        with override_settings(ADC_CLINICAL_SYNTHETIC=True):
            with self.assertRaises(CommandError):
                call_command('configure_prescription_rehearsal', *args, stdout=StringIO())
            with self.assertRaises(CommandError):
                call_command('configure_supplies_rehearsal', '--synthetic-only', '--operator', self.tech.username,
                    '--clinic', self.a.clinic_code, 'item', '--kind', 'MATERIAL', '--code', 'TEST', '--name', '演练条目',
                    '--unit', '件', stdout=StringIO())
        self.assertFalse(PrescriptionCatalogueItem.objects.exists())
        self.assertFalse(StockItem.objects.exists())


@override_settings(ADC_CLINICAL_SYNTHETIC=False, ADC_READ_ONLY=False)
class ClinicInsuranceEstimationTests(ApprovalFixture, InsuranceFixtureMixin, TransactionTestCase):
    def test_enabled_store_uses_formal_preparation_with_independent_review(self):
        self.operator = self.add_activation_reviewer()
        self.enable('INSURANCE_ESTIMATION')
        catalogue = self.catalogue()
        row = self.arrangement(catalogue)
        self.assertEqual(row.clinic_id, self.a.pk)
        self.assertEqual(row.reviewed_by_id, self.f2.pk)
        self.assertEqual(self.mapping(catalogue).state, 'CONFIRMED')
        self.assertEqual(self.create(self.eligibility_preview(), self.front).clinic_id, self.a.pk)


@override_settings(ADC_CLINICAL_SYNTHETIC=False, ADC_READ_ONLY=False)
class ClinicInsuranceQuoteTests(ApprovalFixture, SettlementFixture, TransactionTestCase):
    def test_formal_quote_reads_original_invoice_without_claim_or_simulation(self):
        with override_settings(ADC_CLINICAL_SYNTHETIC=True):
            self.setup_settlement()
        self.operator = self.add_activation_reviewer()
        self.enable('INSURANCE_ESTIMATION')
        self.assertEqual(quote_source(self.front, self.invoice.pk)['snapshot']['total'], '1000.00')
        client = WorkspaceClient()
        client.force_login(self.front)
        url = reverse('insurance_settlement_new', args=[self.invoice.pk])
        self.assertContains(client.get(url), '本页提供院内估算')
        self.assertEqual(client.post(url, {'action': 'preview'}).status_code, 403)
        with self.assertRaises(PermissionDenied):
            self.request_preview()
        self.assertFalse(SettlementRequest.objects.exists())

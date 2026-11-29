"""PostgreSQL constraints and concurrent confirmation for clinic capabilities."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

from django.db import IntegrityError, close_old_connections, connection, transaction
from django.http import Http404
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from accounts.models import RoleAssignment, UserAccount
from adc_core.rules import RuleError
from care.models import AuditEvent, Invoice
from care.services import complete_visit, review_allergies
from clinical import encounters, prescriptions
from clinical.prescription_models import PrescriptionCatalogueItem, PrescriptionDuty
from registry.models import Clinic, ClinicModuleActivation, ClinicModuleActivationRequest
from registry.module_activation import (
    confirm_activation_request,
    confirm_activation_review,
    module_enabled,
    prepare_activation_request,
    prepare_activation_review,
)
from tests.test_clinic_module_activation import ApprovalFixture
from tests.test_clinical_authority import AuthorityFixture
from workspaces.models import WorkspaceContext


@override_settings(ADC_CLINICAL_SYNTHETIC=False)
class ClinicModuleActivationProtocolTests(TransactionTestCase):
    password = 'Isolated-module-confirmation-only-2026'

    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql')
        self.clinic = Clinic.objects.create(
            clinic_code='ACTIVATION-PROTOCOL', name='能力核验门店', postal_address='隔离地址',
            supervisor_name='核验岗位', phone='00000', email='activation@example.test', area_sqm=50,
        )
        self.requester = self.manager('activation-protocol-requester')
        self.reviewer = self.manager('activation-protocol-reviewer')

    def manager(self, username):
        actor = UserAccount.objects.create_user(username=username, password=self.password)
        RoleAssignment.objects.create(user=actor, clinic=self.clinic, role='MANAGER', scope_kind='CLINIC')
        actor._adc_workspace = WorkspaceContext.objects.create(user=actor, clinic=self.clinic, role='MANAGER')
        return actor

    def request(self, module, mode, actor=None):
        actor = actor or self.requester
        preview = prepare_activation_request(actor=actor, module_code=module, operating_mode=mode, reason='独立核对本店能力')
        return confirm_activation_request(actor=actor, proposal_token=preview['proposal_token'],
                                          operator_password=self.password, confirmed=True)[0]

    @staticmethod
    def preview(row, actor):
        return prepare_activation_review(actor=actor, request_id=row.pk, decision='approve')['proposal_token']

    def confirm(self, actor, token):
        return confirm_activation_review(actor=actor, proposal_token=token, operator_password=self.password, confirmed=True)

    def race(self, operations):
        start = Barrier(len(operations))

        def run(actor_id, workspace, token):
            close_old_connections()
            try:
                actor = UserAccount.objects.get(pk=actor_id)
                actor._adc_workspace = WorkspaceContext.objects.get(pk=workspace, user_id=actor_id)
                start.wait(timeout=15)
                try:
                    row, replay = self.confirm(actor, token)
                    return row.state, replay
                except RuleError as exc:
                    return 'STALE', str(exc)
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=len(operations)) as pool:
            jobs = [pool.submit(run, actor.pk, actor._adc_workspace.pk, token) for actor, token in operations]
            return [job.result(timeout=60) for job in jobs]

    def test_database_rejects_self_review_on_request_and_effective_state(self):
        with self.assertRaises(IntegrityError) as failure, transaction.atomic():
            ClinicModuleActivation.objects.create(
                clinic=self.clinic, module_code='PRESCRIPTION', operating_mode='PRODUCTION',
                requested_by=self.requester, reviewed_by=self.requester, reason='验证原子职责隔离', operation_id=uuid4(),
            )
        self.assertEqual(failure.exception.__cause__.diag.constraint_name, 'clinic_module_activation_two_people')
        row = self.request('PRESCRIPTION', 'PRODUCTION')
        with self.assertRaises(IntegrityError) as failure, transaction.atomic():
            ClinicModuleActivationRequest.objects.filter(pk=row.pk).update(
                state='APPROVED', reviewed_by=self.requester, reviewed_at=timezone.now(), review_operation_id=uuid4(),
            )
        self.assertEqual(failure.exception.__cause__.diag.constraint_name, 'clinic_module_request_two_people')
        row.refresh_from_db()
        self.assertEqual(row.state, 'PENDING')
        self.assertFalse(module_enabled(self.clinic.pk, 'PRESCRIPTION'))

    def test_database_retains_pending_and_terminal_history(self):
        row = self.request('PRESCRIPTION', 'PRODUCTION')
        rows = ClinicModuleActivationRequest.objects.filter(pk=row.pk)
        with self.assertRaises(IntegrityError), transaction.atomic():
            rows.delete()
        self.confirm(self.reviewer, self.preview(row, self.reviewer))
        with self.assertRaises(IntegrityError), transaction.atomic():
            rows.update(reason='试图覆盖已保留决定')
        with self.assertRaises(IntegrityError), transaction.atomic():
            rows.delete()
        with self.assertRaises(IntegrityError), transaction.atomic():
            ClinicModuleActivation.objects.filter(clinic=self.clinic, module_code='PRESCRIPTION').delete()
        self.assertTrue(module_enabled(self.clinic.pk, 'PRESCRIPTION'))

    def test_concurrent_enable_dispensing_and_disable_prescription_cannot_both_succeed(self):
        first = self.request('PRESCRIPTION', 'PRODUCTION')
        self.confirm(self.reviewer, self.preview(first, self.reviewer))
        other_requester = self.manager('activation-protocol-other-requester')
        other_reviewer = self.manager('activation-protocol-other-reviewer')
        stop = self.request('PRESCRIPTION', 'DISABLED')
        dispense = self.request('DISPENSING', 'PRODUCTION', other_requester)

        outcomes = self.race([(self.reviewer, self.preview(stop, self.reviewer)),
                              (other_reviewer, self.preview(dispense, other_reviewer))])

        self.assertCountEqual([state for state, _ in outcomes], ['APPROVED', 'STALE'])
        self.assertEqual(
            AuditEvent.objects.filter(event_type='CLINIC_MODULE_REVIEWED', subject_key__in=[str(stop.pk), str(dispense.pk)]).count(),
            1,
        )
        states = dict(ClinicModuleActivation.objects.filter(clinic=self.clinic).values_list('module_code', 'operating_mode'))
        self.assertFalse(states.get('DISPENSING') == 'PRODUCTION' and states['PRESCRIPTION'] != 'PRODUCTION')

    def test_concurrent_same_confirmation_replays_once_without_second_audit(self):
        row = self.request('SUPPLIES_NURSING', 'PRODUCTION')
        token = self.preview(row, self.reviewer)
        outcomes = self.race([(self.reviewer, token), (self.reviewer, token)])
        self.assertCountEqual(outcomes, [('APPROVED', False), ('APPROVED', True)])
        self.assertEqual(AuditEvent.objects.filter(event_type='CLINIC_MODULE_REVIEWED', subject_key=str(row.pk)).count(), 1)
        self.assertEqual(ClinicModuleActivation.objects.get(clinic=self.clinic, module_code='SUPPLIES_NURSING').operating_revision, 1)

    @override_settings(ADC_CLINICAL_SYNTHETIC=True, ADC_STOCK_REHEARSAL=True)
    def test_explicit_suspension_overrides_legacy_rehearsal_flag(self):
        module = 'SUPPLIES_NURSING'
        self.assertTrue(module_enabled(self.clinic.pk, module))
        for mode, enabled in [('REHEARSAL', True), ('DISABLED', False), ('REHEARSAL', True)]:
            row = self.request(module, mode)
            self.confirm(self.reviewer, self.preview(row, self.reviewer))
            self.assertEqual(module_enabled(self.clinic.pk, module), enabled)


@override_settings(ADC_CLINICAL_SYNTHETIC=False, ADC_READ_ONLY=False)
class ClinicPrescriptionSuspensionTests(ApprovalFixture, AuthorityFixture, TransactionTestCase):
    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql')
        self.setup_authority()
        self.operator = self.add_activation_reviewer()
        self.authorize(source_kind='DOCUMENT', source_reference='ISOLATED-DOCUMENT', issuer='隔离验收资料')

    def submit_prescription(self, visit):
        head, _ = encounters.start_encounter(actor=self.doc, visit_id=visit.pk,
            expected_visit_version=visit.lock_version, operation_id=uuid4())
        now = timezone.now()
        encounters.change_draft(actor=self.doc, visit_id=visit.pk, expected_revision=head.revision,
            operation_id=uuid4(), action='NOTES', fields=dict(
                chief_complaint='隔离验收主诉', examination='经核对检查记录', history_review='UNAVAILABLE',
                history_id=None, history_discrepancy='', history_assessment='面谈依据待核对', dentition='PERMANENT',
                observed_at=now.isoformat(),
            ))
        preview = encounters.prepare_record(actor=self.doc, visit_id=visit.pk)
        encounters.confirm_record(actor=self.doc, proposal_token=preview['proposal_token'], confirmed=True)
        visit.refresh_from_db()
        review_allergies(actor=self.doc, visit_id=visit.pk, expected_version=visit.lock_version,
                         patient_version=visit.patient.allergy_info_version, status='NO_KNOWN')
        PrescriptionDuty.objects.create(user=self.doc, clinic=self.a, kind='PRESCRIBE', reference='ISOLATED-DUTY',
            valid_from=now - timedelta(days=1), valid_until=now + timedelta(days=30))
        item = PrescriptionCatalogueItem.objects.create(clinic=self.a, code='ISOLATED-ITEM', name='隔离核验目录',
            strength='核验规格', route='ORAL', dose_unit='份', quantity_unit='份')
        visit.refresh_from_db()
        record = prescriptions.current_record(visit)
        _, token = prescriptions.prepare_submit(self.doc, visit, record.pk, None, '核对隔离病历后提交',
            [dict(item_id=item.pk, dose='1', frequency=1, days=1, quantity=1)])
        return prescriptions.confirm(self.doc, token, True)[0]

    def test_formal_pending_prescription_still_blocks_checkout_after_suspension(self):
        self.enable('PRESCRIPTION')
        self.assertFalse(module_enabled(self.a.pk, 'DISPENSING'))
        visit = self.checked_visit()
        version = self.submit_prescription(visit)
        stop, _ = self.decide_module(self.request_module('PRESCRIPTION', 'DISABLED'))
        self.assertEqual(stop.state, 'APPROVED')
        self.assertFalse(module_enabled(self.a.pk, 'PRESCRIPTION'))
        self.assertFalse(module_enabled(self.a.pk, 'DISPENSING'))

        for outcome in ('NO_TREATMENT', 'TREATED'):
            with self.subTest(outcome=outcome):
                with self.assertRaisesMessage(RuleError, '处方仍待审方或撤回，请先处理处方。'):
                    complete_visit(actor=self.doc, visit_id=visit.pk, expected_version=visit.lock_version,
                                   outcome=outcome, reason='核对本次关闭原因')
                visit.refresh_from_db()
                self.assertEqual(visit.status, 'CHECKED_IN')
                self.assertFalse(Invoice.objects.filter(visit=visit).exists())
        version.refresh_from_db()
        self.assertEqual(version.state, 'PENDING')
        with self.assertRaises(Http404):
            prescriptions.prepare_decision(self.doc, version, 'WITHDRAWN', '核对原待审处方')

        self.enable('PRESCRIPTION')
        _, token = prescriptions.prepare_decision(self.doc, version, 'WITHDRAWN', '核对后撤回待审处方')
        prescriptions.confirm(self.doc, token, True)
        invoice = complete_visit(actor=self.doc, visit_id=visit.pk, expected_version=visit.lock_version,
                                 outcome='NO_TREATMENT', reason='核对无治疗及发药记录')
        self.assertEqual(invoice.visit_id, visit.pk)
        self.assertEqual(invoice.current_record_version.outcome, 'NO_TREATMENT')
        visit.refresh_from_db()
        self.assertEqual(visit.status, 'CLOSED_NO_TREATMENT')

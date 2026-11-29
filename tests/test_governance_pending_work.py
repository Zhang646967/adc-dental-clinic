"""Real PostgreSQL coverage for role-scoped retirement and emergency suspension."""
from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from accounts import governance
from accounts.models import RoleAssignment, UserAccount
from adc_core.rules import RuleError
from care.audit import emit
from clinical import archive_corrections, prescriptions
from clinical.examination_models import ExaminationDuty
from clinical.prescription_models import PrescriptionDuty
from finance.cash_services import confirm_cash_request, confirm_cash_review, prepare_cash, prepare_review
from patients.models import Patient
from portal.models import PatientAccess
from supplies.models import NursingDuty
from tests.test_advance_allocation import AdvanceAllocationFixture
from tests.test_dispensing import DispensingFixture
from tests.test_examination_reports import BODY1, ExaminationFixture
from tests.test_medical_archives import ArchiveFixture
from tests.test_record_copies import CopyFixture
from tests.test_supply_trace import SupplyFixture
from tests.test_v07 import V07Fixture
from workspaces.rules import ROLES


class RetirementChecks:
    def govern(self, target, action, *, token=None, **fields):
        target.refresh_from_db()
        return governance.change_account(actor=self.tech, target_id=target.pk,
            token=token or governance.target_token(self.tech, target), action=action,
            operator_password='test-only-pass-abc', reason='按真实业务状态核对办理交接', **fields)

    def assert_retirement_blocked(self, target, role, category, label, *, clinic=None, count=1):
        grant = RoleAssignment.objects.get(user=target, role=role, clinic=clinic)
        with transaction.atomic():
            self.assertEqual(governance.pending_work(target)[category], count)
            self.assertEqual(governance.pending_work(target, grant=grant)[category], count)
        for action, fields in [('revoke', {'grant_id':grant.pk}), ('disable', {})]:
            with self.subTest(action=action), self.assertRaisesMessage(RuleError, f'{label} {count} 项') as error:
                self.govern(target, action, **fields)
            self.assertNotIn(target.username, str(error.exception))
        self.assertTrue(RoleAssignment.objects.get(pk=grant.pk).is_active)
        self.assertTrue(UserAccount.objects.get(pk=target.pk).is_active)

    def assert_retirement_allowed(self, target, role, clinic=None):
        grant = RoleAssignment.objects.get(user=target, role=role, clinic=clinic)
        self.govern(target, 'revoke', grant_id=grant.pk)
        self.assertFalse(RoleAssignment.objects.get(pk=grant.pk).is_active)
        self.govern(target, 'disable')
        self.assertFalse(UserAccount.objects.get(pk=target.pk).is_active)


class ManagedRoleGovernanceTests(RetirementChecks, V07Fixture, TransactionTestCase):
    def setUp(self):
        self.setup07()
        self.target = UserAccount.objects.create_user(username='governance_role_target', password='isolated-role-password')

    def test_seven_grantable_roles_and_separate_patient_and_technical_authority(self):
        self.assertEqual(set(governance.MANAGED_ROLES) | {'PATIENT','SYSADMIN'}, set(ROLES))
        self.target.dentist = self.d2
        self.target.save(update_fields=['dentist'])
        for role, scope in governance.MANAGED_ROLES.items():
            with self.subTest(role=role):
                clinic = self.a if scope == 'CLINIC' else None
                self.govern(self.target, 'grant', role=role, clinic_id=clinic.pk if clinic else None)
                grant = RoleAssignment.objects.get(user=self.target, role=role)
                self.assertEqual((grant.scope_kind, grant.clinic, grant.is_active), (scope, clinic, True))
                self.govern(self.target, 'disable')
                self.assertFalse(UserAccount.objects.get(pk=self.target.pk).is_active)
                self.assertTrue(RoleAssignment.objects.get(pk=grant.pk).is_active)
                self.govern(self.target, 'enable')
                self.assertTrue(UserAccount.objects.get(pk=self.target.pk).is_active)
                self.govern(self.target, 'revoke', grant_id=grant.pk)
                self.assertFalse(RoleAssignment.objects.get(pk=grant.pk).is_active)
        for role in ('PATIENT', 'SYSADMIN'):
            with self.assertRaises(PermissionDenied):
                self.govern(self.target, 'grant', role=role)
        unbound = Patient.objects.create(name='合成未绑定档案', date_of_birth='2000-01-01', billing_address='合成地址',
            phone='000', emergency_name='合成联系人', emergency_phone='000', created_in_clinic=self.a)
        self.govern(self.target, 'bind_patient', patient_no=unbound.patient_no)
        self.assertTrue(PatientAccess.objects.get(user=self.target).is_active)
        self.govern(self.target, 'disable')
        self.assertFalse(UserAccount.objects.get(pk=self.target.pk).is_active)
        self.govern(self.target, 'enable')
        self.govern(self.target, 'disable_patient_access')
        self.assertFalse(PatientAccess.objects.get(user=self.target).is_active)
        another_technical = UserAccount.objects.create_user(username='other_governance_technical')
        RoleAssignment.objects.create(user=another_technical, role='SYSADMIN', scope_kind='TECHNICAL')
        with self.assertRaises(PermissionDenied):
            self.govern(another_technical, 'disable')
        with self.assertRaises(PermissionDenied):
            self.govern(self.tech, 'security_suspend')

    def test_account_digest_rejects_aba_status_replay(self):
        old = governance.target_token(self.tech, self.target)
        self.govern(self.target, 'disable')
        self.govern(self.target, 'enable')
        with self.assertRaisesMessage(RuleError, '已变化'):
            self.govern(self.target, 'grant', token=old, role='HQ')
        self.assertFalse(RoleAssignment.objects.filter(user=self.target).exists())


@override_settings(ADC_CLINICAL_SYNTHETIC=True, ADC_PRESCRIPTION_REHEARSAL=True, ADC_DISPENSING_REHEARSAL=True)
class PharmacyRetirementTests(RetirementChecks, DispensingFixture, TransactionTestCase):
    def setUp(self):
        self.setup_dispensing()

    def test_pending_prescription_blocks_only_its_clinic_and_return_releases(self):
        other = RoleAssignment.objects.create(user=self.rx_user, role='PHARMACIST', scope_kind='CLINIC', clinic=self.b)
        now = timezone.now()
        PrescriptionDuty.objects.create(user=self.rx_user, clinic=self.b, kind='REVIEW', reference='OTHER-CLINIC',
            valid_from=now-timedelta(days=1), valid_until=now+timedelta(days=1))
        self.govern(self.rx_user, 'revoke', grant_id=other.pk)
        self.assertFalse(RoleAssignment.objects.get(pk=other.pk).is_active)
        self.ctx(self.rx_user, 'PHARMACIST', self.a)
        self.assert_retirement_blocked(self.rx_user, 'PHARMACIST', 'prescription', '待审处方', clinic=self.a)
        _, token = prescriptions.prepare_decision(self.rx_user, self.version, 'RETURNED', '独立核对需退回本次处方')
        prescriptions.confirm(self.rx_user, token, True)
        self.assert_retirement_allowed(self.rx_user, 'PHARMACIST', self.a)

    def test_partial_dispensing_blocks_until_physical_work_is_finished(self):
        line = self.priced()
        self.perform('ISSUE', line_id=line.pk, quantity=2)
        self.assert_retirement_blocked(self.rx_user, 'PHARMACIST', 'dispensing', '待调配或发药', clinic=self.a)
        self.perform('ISSUE', line_id=line.pk, quantity=4)
        self.assert_retirement_allowed(self.rx_user, 'PHARMACIST', self.a)

    def test_security_suspension_never_evaluates_pending_work(self):
        self.assert_retirement_blocked(self.rx_user, 'PHARMACIST', 'prescription', '待审处方', clinic=self.a)
        assignments = list(RoleAssignment.objects.filter(user=self.rx_user).values())
        with patch('accounts.governance.pending_work', side_effect=AssertionError('emergency checked pending work')):
            self.govern(self.rx_user, 'security_suspend')
        self.rx_user.refresh_from_db()
        self.version.refresh_from_db()
        self.assertFalse(self.rx_user.is_active)
        self.assertFalse(self.rx_user.has_usable_password())
        self.assertEqual(self.version.state, 'PENDING')
        self.assertEqual(list(RoleAssignment.objects.filter(user=self.rx_user).values()), assignments)


@override_settings(ADC_CLINICAL_SYNTHETIC=True, ADC_PRESCRIPTION_REHEARSAL=True, ADC_DISPENSING_REHEARSAL=True,
                   ADC_STOCK_REHEARSAL=True)
class NursingRetirementTests(RetirementChecks, SupplyFixture, TransactionTestCase):
    def setUp(self):
        self.setup_supplies()

    def test_nursing_in_progress_idles_only_when_encounter_has_closed(self):
        other = RoleAssignment.objects.create(user=self.nurse, role='NURSE', scope_kind='CLINIC', clinic=self.b)
        now = timezone.now()
        NursingDuty.objects.create(user=self.nurse, clinic=self.b, kind='EXECUTE', reference='OTHER-CLINIC',
            valid_from=now-timedelta(days=1), valid_until=now+timedelta(days=1))
        self.govern(self.nurse, 'revoke', grant_id=other.pk)
        self.assertFalse(RoleAssignment.objects.get(pk=other.pk).is_active)
        self.ctx(self.nurse, 'NURSE', self.a)
        self.assert_retirement_blocked(self.nurse, 'NURSE', 'nursing', '护理在诊待办', clinic=self.a)
        _, token = prescriptions.prepare_decision(self.rx_user, self.version, 'RETURNED', '独立核对需退回本次处方')
        prescriptions.confirm(self.rx_user, token, True)
        self.work('ESCALATE')
        with transaction.atomic():
            self.assertEqual(governance.pending_work(self.nurse)['nursing'], 1)
        self.close('NO_TREATMENT')
        self.assert_retirement_allowed(self.nurse, 'NURSE', self.a)

    def test_emergency_suspends_nurse_without_workload_lookup(self):
        self.assert_retirement_blocked(self.nurse, 'NURSE', 'nursing', '护理在诊待办', clinic=self.a)
        with patch('accounts.governance.pending_work', side_effect=AssertionError('emergency checked pending work')):
            self.govern(self.nurse, 'security_suspend')
        self.nurse.refresh_from_db()
        self.visit.refresh_from_db()
        self.assertFalse(self.nurse.is_active)
        self.assertEqual(self.visit.status, 'CHECKED_IN')


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class ExaminationRetirementTests(RetirementChecks, ExaminationFixture, TransactionTestCase):
    def setUp(self):
        self.setup_examinations()

    def test_submitted_report_blocks_assigned_reviewer_until_a_real_decision(self):
        order = self.open_order()
        self.execute(order)
        self.step(order, 'SUBMIT', body=BODY1)
        self.assert_retirement_blocked(self.reviewer, 'DENTIST', 'examination', '待审检查报告')
        self.step(order, 'RETURN', self.reviewer, reason='核对结论后退回完善')
        self.assert_retirement_allowed(self.reviewer, 'DENTIST')

    def test_account_token_detects_exam_duty_revoke_and_restore_with_same_period(self):
        duty = ExaminationDuty.objects.get(user=self.reviewer, project=self.project, kind='REVIEW')
        old = governance.target_token(self.tech, self.reviewer)
        for active in (False, True):
            duty.is_active = active
            duty.save(update_fields=['is_active'])
            emit(self.manager, 'CLINIC_MAINTENANCE_CONFIRMED', duty, summary={'active':active})
        with self.assertRaisesMessage(RuleError, '已变化'):
            self.govern(self.reviewer, 'grant', token=old, role='HQ')


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class ArchiveRetirementTests(RetirementChecks, ArchiveFixture, TransactionTestCase):
    def setUp(self):
        self.setup_archive()

    def test_pending_archive_blocks_assigned_reviewer_until_decision(self):
        self.ready()
        row = self.submit_archive()
        self.assert_retirement_blocked(self.reviewer, 'DENTIST', 'archive', '待审病历归档或补正')
        self.approve(row, decision='RETURN')
        self.assert_retirement_allowed(self.reviewer, 'DENTIST')

    def test_pending_amendment_blocks_assigned_reviewer_until_decision(self):
        self.fixed()
        self.amend_draft()
        row = self.amendment()
        self.assert_retirement_blocked(self.reviewer, 'DENTIST', 'archive', '待审病历归档或补正')
        decision = archive_corrections.prepare_review(actor=self.reviewer, amendment_id=row.pk,
                                                      decision='RETURN', note='核对后退回本次补正')
        archive_corrections.confirm_review(actor=self.reviewer, proposal_token=decision['proposal_token'], confirmed=True)
        self.assert_retirement_allowed(self.reviewer, 'DENTIST')


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class CopyRetirementTests(RetirementChecks, CopyFixture, TransactionTestCase):
    def setUp(self):
        self.setup_copy()

    def test_copy_review_blocks_assigned_reviewer_until_decision(self):
        row = self.verified()
        self.assert_retirement_blocked(self.reviewer, 'DENTIST', 'copy', '待办病历副本')
        self.do(self.reviewer, 'REVIEW', row, decision='REJECT', message='按本次准确材料审核后作出决定')
        self.assert_retirement_allowed(self.reviewer, 'DENTIST')


class AdvanceRetirementTests(RetirementChecks, AdvanceAllocationFixture, TransactionTestCase):
    def test_allocation_and_refund_keep_finance_open_until_independent_review(self):
        from workspaces.models import WorkspaceContext

        self.tech._adc_workspace = WorkspaceContext.objects.create(user=self.tech, role='SYSADMIN')
        _, invoice = self.billed()
        receipt = self.receipt()
        allocation = self.request(receipt, [(invoice.pk, '80.00')])
        preview = prepare_cash(actor=self.front, source_type='advance_refund', source_id=receipt.pk,
            kind='REFUND', amount='10.00', occurred_on=self.today, reason='核对本次原渠道退回', reference='SYNTH-GOV-REFUND')
        refund, _ = confirm_cash_request(actor=self.front, proposal_token=preview['proposal_token'], confirmed=True)
        self.assert_retirement_blocked(self.fin, 'FINANCE', 'advance_funds', '待复核预收抵扣或退款', count=2)
        other = RoleAssignment.objects.get(user=self.front, role='FRONT_DESK', clinic=self.b)
        self.govern(self.front, 'revoke', grant_id=other.pk)
        self.assertFalse(RoleAssignment.objects.get(pk=other.pk).is_active)
        self.decide(allocation, decision='reject')
        self.assert_retirement_blocked(self.fin, 'FINANCE', 'advance_funds', '待复核预收抵扣或退款')
        review = prepare_review(actor=self.fin, entry_id=refund.pk, decision='reject', reason='已复核原渠道依据')
        confirm_cash_review(actor=self.fin, proposal_token=review['proposal_token'], confirmed=True)
        self.assert_retirement_allowed(self.fin, 'FINANCE')

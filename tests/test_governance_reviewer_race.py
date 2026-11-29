"""PostgreSQL races between assigning an independent reviewer and retiring their account."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event

from django.core.exceptions import PermissionDenied
from django.db import close_old_connections, connection, connections, transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from accounts.models import RoleAssignment, UserAccount
from adc_core.rules import RuleError
from clinical import archive_corrections, archives, record_copies
from clinical.archive_models import ArchiveAmendment, ArchiveSubmission
from clinical.copy_models import RecordCopyEvent
from tests.test_governance_pending_work import RetirementChecks
from tests.test_medical_archives import ArchiveFixture
from tests.test_record_copies import CopyFixture
from workspaces.models import WorkspaceContext


class ReviewerRaceChecks(RetirementChecks):
    def retire_before_assignment(self, actor, prepared, confirm, *, action, error, message):
        reviewer_id = self.reviewer.pk
        workspace_id = actor._adc_workspace.pk
        lock_requested = Event()

        def observe_account_lock(execute, sql, params, many, context):
            if 'FOR UPDATE' in sql:
                if 'FROM "adc_user"' in sql and reviewer_id in (params or ()):
                    lock_requested.set()
                if any(f'FROM "{table}"' in sql for table in ('adc_visit', 'adc_clinical_archive', 'adc_record_copy_request')):
                    self.assertTrue(lock_requested.is_set(), 'a source row was locked before the reviewer')
            return execute(sql, params, many, context)

        def assign():
            close_old_connections()
            try:
                author = UserAccount.objects.get(pk=actor.pk)
                author._adc_workspace = WorkspaceContext.objects.get(pk=workspace_id)
                with connection.execute_wrapper(observe_account_lock):
                    confirm(actor=author, proposal_token=prepared['proposal_token'], confirmed=True)
            finally:
                connections.close_all()

        fields = {}
        if action == 'revoke':
            fields['grant_id'] = RoleAssignment.objects.get(user_id=reviewer_id, role='DENTIST').pk
        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction.atomic():
                self.govern(self.reviewer, action, **fields)
                pending = pool.submit(assign)
                self.assertTrue(lock_requested.wait(timeout=10), 'assignment did not lock the selected reviewer')
                self.assertFalse(pending.done(), 'assignment finished before account retirement committed')
            with self.assertRaisesMessage(error, message):
                pending.result(timeout=10)


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class ArchiveReviewerRetirementRaceTests(ReviewerRaceChecks, ArchiveFixture, TransactionTestCase):
    def setUp(self):
        self.setup_archive()

    def test_archive_assignment_cannot_follow_reviewer_role_revocation(self):
        self.ready()
        prepared = archives.prepare_submit(actor=self.doc, visit_id=self.v.pk, reason='核对准确版本申请留存。')
        self.retire_before_assignment(self.doc, prepared, archives.confirm_submit, action='revoke',
                                      error=RuleError, message='没有所选有效的独立医务归档审核人')
        self.assertFalse(ArchiveSubmission.objects.filter(state='PENDING').exists())

    def test_amendment_assignment_cannot_follow_reviewer_account_disabling(self):
        self.fixed()
        self.amend_draft()
        prepared = archive_corrections.prepare_submit(actor=self.doc, visit_id=self.v.pk, target='DOCUMENT',
                                                      reason='复核后申请准确补正。')
        self.retire_before_assignment(self.doc, prepared, archive_corrections.confirm_submit, action='disable',
                                      error=RuleError, message='没有所选有效的独立医务归档审核人')
        self.assertFalse(ArchiveAmendment.objects.exists())


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class CopyReviewerRetirementRaceTests(ReviewerRaceChecks, CopyFixture, TransactionTestCase):
    def setUp(self):
        self.setup_copy()

    def test_copy_assignment_cannot_follow_reviewer_role_revocation(self):
        row = self.request()
        appointment = self.reviewer.clinicalreviewerappointment_set.get(clinic=self.a)
        prepared = record_copies.prepare(actor=self.front, action='VERIFY', request_id=row.pk, fields={
            'decision': 'VERIFY', 'basis': 'IN_PERSON', 'identity_reference': 'SYNTHETIC-COPY-ID',
            'purpose_checked': True, 'pickup_until': timezone.now()+timedelta(days=7), 'reviewer': appointment.pk,
        })
        self.retire_before_assignment(self.front, prepared, record_copies.confirm, action='revoke',
                                      error=PermissionDenied, message='医师工作身份已撤回')
        row.refresh_from_db()
        self.assertEqual(row.state, 'PENDING')
        self.assertIsNone(row.assigned_reviewer_id)
        self.assertFalse(RecordCopyEvent.objects.filter(request=row, action='VERIFY').exists())

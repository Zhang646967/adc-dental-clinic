"""PostgreSQL queue concurrency, lease fencing and worker isolation."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

from django.core.management import call_command
from django.db import close_old_connections, connection, transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from adc_core.operations_store import PrivateStore
from clinical import archive_generation, archives, copy_generation
from clinical.archive_models import ArchiveEvent, ArchivePackage, ArchiveSubmission
from clinical.copy_models import RecordCopyEvent, RecordCopyFile, RecordCopyRequest
from clinical.pdf_jobs import claim
from clinical.pdf_lease_models import PdfJobLease
from coordination.task_rules import ACTION_REASONS
from coordination.task_services import confirm_task, inspect_task, prepare_task
from notifications.models import InboxMessage, NotificationOutbox
from tests.test_medical_archives import ArchiveFixture
from tests.test_record_copies import CopyFixture


def next_batch(generate_batch):
    close_old_connections()
    try:
        return generate_batch(limit=1)
    finally:
        close_old_connections()


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class ArchiveWorkerScalingTests(ArchiveFixture, TransactionTestCase):
    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql')
        self.setup_archive()

    def approved_archive(self, visit):
        self.close_care(visit)
        self.save(visit)
        self.confirm_doc(visit)
        proposal = archives.prepare_submit(actor=self.doc, visit_id=visit.pk, reason='核对后申请准确归档。')
        row, _ = archives.confirm_submit(actor=self.doc, proposal_token=proposal['proposal_token'], confirmed=True)
        return self.approve(row)

    def test_distinct_archives_render_concurrently_and_publish_once_each(self):
        first = self.approved_archive(self.v)
        second = self.approved_archive(self.another())
        barrier = Barrier(2, timeout=10)
        renderer = archive_generation.render

        def concurrent_render(*args, **kwargs):
            barrier.wait()
            return renderer(*args, **kwargs)

        with patch.object(archive_generation, 'render', side_effect=concurrent_render) as rendered:
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(next_batch, archive_generation.generate_batch) for _ in range(2)]
                results = [future.result(timeout=15)[0] for future in futures]
        self.assertEqual(rendered.call_count, 2)
        self.assertCountEqual([row['id'] for row in results if row['published']], [first.pk, second.pk])
        self.assertEqual(ArchivePackage.objects.count(), 2)
        self.assertEqual(ArchiveEvent.objects.filter(action='GENERATION_PUBLISHED').count(), 2)
        self.assertFalse(PdfJobLease.objects.exists())

    def test_locked_first_archive_does_not_block_next_ready_job(self):
        first = self.approved_archive(self.v)
        second = self.approved_archive(self.another())
        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction.atomic():
                ArchiveSubmission.objects.select_for_update().get(pk=first.pk)
                result = pool.submit(next_batch, archive_generation.generate_batch).result(timeout=8)
        self.assertEqual(result, [{'id': second.pk, 'state': 'PUBLISHED', 'published': True}])
        first.refresh_from_db()
        self.assertEqual((first.state, first.attempts), ('APPROVED', 0))

    def test_expired_archive_lease_allows_reclaim_and_fences_old_publication(self):
        job = self.approved_archive(self.v)
        jobs = archive_generation._jobs().filter(pk=job.pk)
        original, original_token = claim(jobs)
        self.assertIsNone(claim(jobs))
        self.assertFalse(archive_generation.generate(job.pk)['published'])
        PdfJobLease.objects.filter(token=original_token).update(lease_until=timezone.now() - timedelta(seconds=1))
        replacement, replacement_token = claim(jobs)
        self.assertEqual(replacement.pk, original.pk)
        self.assertNotEqual(replacement_token, original_token)
        self.assertFalse(archive_generation._finish(original, original_token, None, {}, 'PDF_RENDER_FAILED')['published'])
        self.assertEqual(PdfJobLease.objects.get().token, replacement_token)
        self.assertTrue(archive_generation._generate_claimed(replacement, replacement_token)['published'])
        self.assertFalse(PdfJobLease.objects.exists())
        job.refresh_from_db()
        self.assertEqual((job.state, job.attempts), ('PUBLISHED', 1))
        self.assertEqual(ArchivePackage.objects.filter(submission=job).count(), 1)


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class CopyWorkerScalingTests(CopyFixture, TransactionTestCase):
    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql')
        self.setup_copy()

    def test_distinct_copies_render_concurrently_and_publish_once_each(self):
        first = self.approved()
        _, other_request = self.proxy()
        second = self.approved(other_request)
        barrier = Barrier(2, timeout=10)
        renderer = copy_generation.render

        def concurrent_render(content):
            barrier.wait()
            return renderer(content)

        with patch.object(copy_generation, 'render', side_effect=concurrent_render) as rendered:
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(next_batch, copy_generation.generate_batch) for _ in range(2)]
                results = [future.result(timeout=15)[0] for future in futures]
        self.assertEqual(rendered.call_count, 2)
        self.assertCountEqual([row['id'] for row in results if row['published']], [first.pk, second.pk])
        self.assertEqual(RecordCopyFile.objects.count(), 2)
        self.assertEqual(RecordCopyEvent.objects.filter(action='GENERATION_READY').count(), 2)
        self.assertFalse(PdfJobLease.objects.exists())

    def test_expired_copy_lease_allows_reclaim_and_fences_old_publication(self):
        job = self.approved()
        jobs = copy_generation._jobs().filter(pk=job.pk)
        original, original_token = claim(jobs)
        self.assertIsNone(claim(jobs))
        PdfJobLease.objects.filter(token=original_token).update(lease_until=timezone.now() - timedelta(seconds=1))
        replacement, replacement_token = claim(jobs)
        self.assertNotEqual(replacement_token, original_token)
        self.assertFalse(copy_generation._generate_claimed(original, original_token)['published'])
        self.assertEqual(PdfJobLease.objects.get().token, replacement_token)
        self.assertTrue(copy_generation._generate_claimed(replacement, replacement_token)['published'])
        job.refresh_from_db()
        self.assertEqual((job.state, job.attempts), ('READY', 1))
        self.assertEqual(RecordCopyFile.objects.filter(request=job).count(), 1)

    def test_notifications_and_pdf_roles_are_isolated_and_keep_distinct_heartbeat_files(self):
        first = self.approved()
        _, other_request = self.proxy()
        copies = [first, self.approved(other_request)]
        self.slot1.booking_paused = True
        self.slot1.intake_revision = 1
        self.slot1.save(update_fields=['booking_paused', 'intake_revision'])
        _, token = inspect_task(actor=self.manager, slot_id=self.slot1.pk)
        proposal = prepare_task(actor=self.manager, slot_id=self.slot1.pk, task_id=None, state_token=token,
                                action='open', reason=ACTION_REASONS['open'][0], purpose='REPLACE')
        confirm_task(actor=self.manager, slot_id=self.slot1.pk, task_id=None,
                     proposal_token=proposal['proposal_token'], confirmed=True)
        queued = NotificationOutbox.objects.get()
        clock = {'utc': 1_795_960_000.0, 'mono': 100.0, 'boot': '0' * 36}
        with TemporaryDirectory() as folder, patch.dict(os.environ, {
            'ADC_OPERATIONS_INSTANCE': 'adc_test_pdf_roles', 'ADC_READ_ONLY': '0',
            'ADC_WORKER_DIRECTORY': str(Path(folder) / 'worker'),
        }), patch('adc_core.operations.clock', return_value=clock):
            store = PrivateStore(Path(folder) / 'worker')
            report = io.StringIO()
            with store.lock('worker.lock'):
                call_command('dispatch_notifications', role='pdf', batch_size=2, stdout=report)
            self.assertEqual(json.loads(report.getvalue()), dict(role='pdf', processed=2, published=2, failed=0))
            queued.refresh_from_db()
            self.assertEqual(queued.state, 'PENDING')
            self.assertFalse(InboxMessage.objects.exists())
            self.assertEqual(RecordCopyRequest.objects.filter(pk__in=[row.pk for row in copies], state='READY').count(), 2)
            with self.assertRaises(FileNotFoundError):
                store.read('heartbeat.json')
            pdf_pulse = store.read('heartbeat-pdf.json')
            self.assertEqual((pdf_pulse['role'], pdf_pulse['at']['boot']), ('pdf', clock['boot']))
            extra = self.approved()
            call_command('dispatch_notifications', role='notifications', batch_size=2, stdout=io.StringIO())
            queued.refresh_from_db()
            extra.refresh_from_db()
            self.assertEqual(queued.state, 'DELIVERED')
            self.assertTrue(InboxMessage.objects.exists())
            self.assertEqual(extra.state, 'APPROVED')
            notice_pulse = store.read('heartbeat-notifications.json')
            self.assertEqual(notice_pulse.pop('role'), 'notifications')
            self.assertEqual(store.read('heartbeat.json'), notice_pulse)
            self.assertEqual(store.read('heartbeat-pdf.json'), pdf_pulse)

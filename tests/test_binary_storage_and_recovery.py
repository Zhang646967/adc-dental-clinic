"""Six ordinary writers, legacy transitions and PostgreSQL/object recovery evidence."""
import hashlib
import io
from pathlib import Path
import tempfile
import uuid
from unittest.mock import patch

from PIL import Image
from psycopg import sql
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command, CommandError
from django.db import DatabaseError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import RoleAssignment, UserAccount
from accounts.external_models import WebLoginTicket
from adc_core.binary_storage import BINARY_MODELS, read_binary
from adc_core.storage import StorageError
from clinical import record_copies
from finance import payment_account_services, statement_services
from insurance import services as insurance_services
from registry.profile_services import upload_media
from scripts.recovery_facts import collect, compare
from tests.test_financial_evidence import EvidenceFixture
from tests.test_record_copies import CopyFixture
from tests.workspace_client import WorkspaceClient


@override_settings(
    ADC_CLINICAL_SYNTHETIC=True,
    ADC_OBJECT_STORAGE_ENABLED=False,
    ADC_OBJECT_STORAGE_DUAL_WRITE=True,
    ADC_OBJECT_STORAGE_BACKEND='local_private',
    ADC_PATIENT_AUTH_MODE='live',
    ADC_PATIENT_IDENTITY_PROVIDER='disabled',
    ADC_WECHAT_MINI_APP_ID='wx0000000000000001',
    ADC_WECHAT_MINI_APP_SECRET='isolated-provider-test-only',
    ADC_WECHAT_QR_ENABLED=True,
)
class BinaryStorageRecoveryTests(CopyFixture, TransactionTestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.object_root = Path(temporary.name) / 'private'
        storage = override_settings(ADC_OBJECT_STORAGE_ROOT=self.object_root)
        storage.enable()
        self.addCleanup(storage.disable)

    def _six_artifacts(self):
        self.setup_copy()
        copies = self.ready_copy()
        finance = UserAccount.objects.create_user(username='isolated-binary-finance')
        RoleAssignment.objects.create(user=finance, role='FINANCE', scope_kind='CHAIN')
        self.ctx(finance, 'FINANCE')
        self.ctx(self.manager, 'MANAGER', self.a)
        self.today = timezone.localdate()

        account = payment_account_services.prepare_account(
            actor=finance, clinic_id=self.a.pk, code='BIN-PG', method='BANK_TRANSFER')
        account, _ = payment_account_services.confirm_account(
            actor=finance, proposal_token=account['proposal_token'], confirmed=True)
        batch = statement_services.prepare_import(
            actor=self.manager, payment_account_id=account.pk, source_bytes=EvidenceFixture.raw(self))
        batch, _ = statement_services.confirm_import(
            actor=self.manager, proposal_token=batch['proposal_token'], confirmed=True)

        source = insurance_services.prepare_catalogue(actor=finance)
        source, _ = insurance_services.confirm_preparation(
            actor=finance, proposal_token=source['proposal_token'], confirmed=True)

        image = io.BytesIO()
        Image.new('RGB', (32, 32), '#cc9955').save(image, format='PNG')
        profile = upload_media(actor=self.manager, kind='clinic',
            uploaded=SimpleUploadedFile('isolated.png', image.getvalue(), content_type='image/png'),
            alt_text='合成验证用门店图片')
        self.client_qr = Client()
        with patch('accounts.auth_providers.mini_login_image', return_value=image.getvalue()):
            response = self.client_qr.post(reverse('patient_wechat_qr_start'))
        self.assertEqual(response.status_code, 200)
        ticket = WebLoginTicket.objects.get(pk=response.json()['data']['ticket'])
        self.catalogue_actor = finance
        self.copy_request = copies
        rows = [ticket, profile, source, batch, self.pkg, copies.file]
        self.assertEqual([row._meta.label_lower for row in rows], [spec.model for spec in BINARY_MODELS])
        return rows

    def _download_outputs(self, rows):
        ticket, photo, source, _, archive, _ = rows
        qr = self.client_qr.get(reverse('patient_wechat_qr_image'), {'ticket': ticket.pk.hex})
        self.assertEqual(qr.content, read_binary(ticket))
        for actor, row, route in (
                (self.manager, photo, 'profile_media'),
                (self.catalogue_actor, source, 'insurance_source'),
                (self.doc, archive, 'clinical_archive_download')):
            with self.subTest(route=route):
                client = WorkspaceClient()
                client.force_login(actor)
                result = client.get(reverse(route, args=[row.pk]))
                self.assertEqual(result.status_code, 200)
                output = b''.join(result.streaming_content) if result.streaming else result.content
                self.assertEqual(output, read_binary(row))
        token = self.claim(self.copy_request)
        _, output = record_copies.pickup(actor=self.patient_user, token=token)
        self.assertEqual(output, read_binary(rows[-1]))

    def _facts(self):
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            return collect(connection.connection)

    def _ordinary_database_role_cannot_attach(self, row):
        payload = bytes(row.image)
        digest = hashlib.sha256(payload).hexdigest()
        role = sql.Identifier('binary_fixture_' + uuid.uuid4().hex)
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(sql.SQL('CREATE ROLE {} NOLOGIN').format(role))
                cursor.execute(sql.SQL('GRANT SELECT, UPDATE ON adc_profile_media TO {}').format(role))
                cursor.execute(sql.SQL('SET LOCAL ROLE {}').format(role))
            with self.assertRaises(DatabaseError), transaction.atomic():
                type(row).objects.filter(pk=row.pk).update(storage_key='profile-image/' + digest,
                    storage_sha256=digest, storage_size=len(payload))
            with connection.cursor() as cursor:
                cursor.execute('RESET ROLE')
            transaction.set_rollback(True)

    def test_all_six_upgrade_verify_and_purge_without_replacing_evidence(self):
        rows = self._six_artifacts()
        raw = [read_binary(row) for row in rows]
        self.assertTrue(all(raw))
        self.assertTrue(all(not row.storage_key for row in rows))
        original = self._facts()
        self.assertEqual(original['object_manifest']['references'], 0)
        with self.assertRaises(CommandError):
            call_command('migrate_binaries_to_storage', '--verify', stdout=io.StringIO())
        self._ordinary_database_role_cannot_attach(rows[1])

        call_command('migrate_binaries_to_storage', stdout=io.StringIO())
        for spec, row, content in zip(BINARY_MODELS, rows, raw):
            row.refresh_from_db()
            self.assertEqual(bytes(getattr(row, spec.field)), content)
            self.assertEqual(row.storage_key, spec.namespace + '/' + hashlib.sha256(content).hexdigest())
            self.assertEqual(row.storage_size, len(content))
            self.assertEqual(read_binary(row), content)
        moved = self._facts()
        self.assertEqual(moved['object_manifest']['references'], 6)
        call_command('migrate_binaries_to_storage', stdout=io.StringIO())
        self.assertEqual(compare(moved, self._facts())['object_manifest'], moved['object_manifest'])

        # An object fault must not fall back to the still-healthy dual-write bytes.
        failed = rows[-1]
        file = self.object_root / failed.storage_key
        good = file.read_bytes()
        file.write_bytes(bytes([good[0] ^ 1]) + good[1:])
        with self.assertRaises(StorageError):
            read_binary(failed)
        with self.assertRaises(ValueError):
            self._facts()
        with self.assertRaises(CommandError):
            call_command('migrate_binaries_to_storage', '--verify', '--purge-legacy', stdout=io.StringIO())
        for row, spec, content in zip(rows, BINARY_MODELS, raw):
            row.refresh_from_db()
            self.assertEqual(bytes(getattr(row, spec.field)), content)
        file.write_bytes(good)
        self.assertEqual(compare(moved, self._facts())['object_manifest'], moved['object_manifest'])

        call_command('migrate_binaries_to_storage', '--verify', '--purge-legacy', stdout=io.StringIO())
        for spec, row, content in zip(BINARY_MODELS, rows, raw):
            row.refresh_from_db()
            self.assertEqual(bytes(getattr(row, spec.field)), b'')
            self.assertEqual(read_binary(row), content)
            for update in ({spec.field: content}, {'storage_size': row.storage_size + 1},
                           {'storage_key': 'another-object/' + row.storage_sha256},
                           {'storage_key': '', 'storage_sha256': '', 'storage_size': None}):
                with self.subTest(model=spec.model, fields=set(update)), self.assertRaises(DatabaseError), transaction.atomic():
                    type(row).objects.filter(pk=row.pk).update(**update)
        final = self._facts()
        self.assertEqual(final['object_manifest'], moved['object_manifest'])
        self.assertTrue(all(final['tables']['public.' + row._meta.db_table]['sha256'] !=
                            moved['tables']['public.' + row._meta.db_table]['sha256'] for row in rows))
        self._download_outputs(rows)

    @override_settings(ADC_OBJECT_STORAGE_ENABLED=True, ADC_OBJECT_STORAGE_DUAL_WRITE=False)
    def test_all_six_writers_publish_external_only_and_missing_is_closed(self):
        rows = self._six_artifacts()
        for spec, row in zip(BINARY_MODELS, rows):
            self.assertEqual(bytes(getattr(row, spec.field)), b'')
            self.assertTrue(read_binary(row))
        self._download_outputs(rows)
        call_command('migrate_binaries_to_storage', '--verify', stdout=io.StringIO())
        self.assertEqual(self._facts()['object_manifest']['references'], 6)
        (self.object_root / rows[0].storage_key).unlink()
        with self.assertRaises(StorageError):
            read_binary(rows[0])
        self.assertEqual(self.client_qr.get(reverse('patient_wechat_qr_image'), {'ticket': rows[0].pk.hex}).status_code, 409)
        with self.assertRaises(ValueError):
            self._facts()

    @override_settings(ADC_OBJECT_STORAGE_ENABLED=True, ADC_OBJECT_STORAGE_DUAL_WRITE=True)
    def test_all_six_writers_publish_matching_dual_bytes(self):
        rows = self._six_artifacts()
        for spec, row in zip(BINARY_MODELS, rows):
            self.assertEqual(bytes(getattr(row, spec.field)), read_binary(row))
            self.assertTrue(row.storage_key)
        call_command('migrate_binaries_to_storage', '--verify', stdout=io.StringIO())

    def test_legacy_schema_upgrade_retains_each_original_payload(self):
        rows = self._six_artifacts()
        original = [read_binary(row) for row in rows]
        backwards = [('accounts', '0011_mfa_and_session_epoch'),
                     ('registry', '0004_clinic_module_activation'),
                     ('finance', '0016_review_operation_id'),
                     ('insurance', '0004_cancellationrequest_cancellationreview_and_more'),
                     ('clinical', '0026_pdf_job_leases')]
        executor = MigrationExecutor(connection)
        forward = executor.loader.graph.leaf_nodes()
        try:
            executor.migrate(backwards)
            executor = MigrationExecutor(connection)
            historical = executor.loader.project_state(backwards).apps
            for spec, row, expected in zip(BINARY_MODELS, rows, original):
                old = historical.get_model(spec.model).objects.get(pk=row.pk)
                self.assertFalse(hasattr(old, 'storage_key'))
                self.assertEqual(bytes(getattr(old, spec.field)), expected)
        finally:
            MigrationExecutor(connection).migrate(forward)
        for row, expected in zip(rows, original):
            row.refresh_from_db()
            self.assertEqual(row.storage_key, '')
            self.assertEqual(read_binary(row), expected)

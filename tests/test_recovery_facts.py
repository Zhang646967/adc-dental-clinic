"""Real PostgreSQL snapshot, byte-content and schema comparison regressions."""
from copy import deepcopy
from datetime import timedelta
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from django.db import connection
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
import psycopg

from accounts.external_models import WebLoginTicket
from adc_core.storage import put_bytes
from scripts.recovery_facts import LEGACY_METHOD, METHOD, collect, compare


ROOT = Path(__file__).resolve().parents[1]


class DatabaseRecoveryFactsTests(TransactionTestCase):
    def setUp(self):
        connection.ensure_connection()
        self.driver = connection.connection
        self.driver.execute('CREATE TABLE public.recovery_probe (id integer PRIMARY KEY, payload bytea NOT NULL)')
        self.addCleanup(self.driver.execute, 'DROP TABLE IF EXISTS public.recovery_probe')
        self.driver.execute('INSERT INTO public.recovery_probe VALUES (1,%s)', (b'original,csv\r\n\x00\xff',))

    def facts(self, **options):
        with self.driver.transaction():
            self.driver.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            return collect(self.driver, **options)

    def test_all_tables_including_associations_and_binary_content_are_compared(self):
        before = self.facts()
        for name in ('public.adc_user', 'public.adc_user_groups', 'public.django_migrations',
                     'public.adc_statement_batch', 'public.adc_cash_evidence',
                     'public.adc_reconciliation_match', 'public.recovery_probe'):
            self.assertIn(name, before['tables'])
        self.assertEqual(compare(before, self.facts())['tables'], len(before['tables']))
        self.driver.execute('UPDATE public.recovery_probe SET payload=%s WHERE id=1', (b'changed,csv\r\n\x00\xff',))
        with self.assertRaises(ValueError): compare(before, self.facts())

    def test_same_length_binary_substitution_is_not_a_repr_or_row_count_match(self):
        before = self.facts()['tables']['public.recovery_probe']
        self.driver.execute('UPDATE public.recovery_probe SET payload=%s', (b'altered!,csv\r\n\x00\xff',))
        after = self.facts()['tables']['public.recovery_probe']
        self.assertEqual(before['rows'], after['rows'])
        self.assertNotEqual(before['sha256'], after['sha256'])

    def test_binary_summary_matches_the_length_digest_projection_and_legacy_is_explicit(self):
        expected = self.driver.execute("""SELECT encode(sha256(convert_to(
            jsonb_build_object('id', id, 'payload', jsonb_build_array(
            octet_length(payload), encode(sha256(payload), 'hex')))::text, 'UTF8')), 'hex')
            FROM recovery_probe""").fetchone()[0]
        current = self.facts()
        self.assertEqual(current['method'], METHOD)
        self.assertEqual(current['tables']['public.recovery_probe']['sha256'],
                         hashlib.sha256(expected.encode('ascii') + b'\n').hexdigest())
        self.assertEqual(current['object_manifest'], {'references': 0, 'sha256': hashlib.sha256().hexdigest()})
        prior = self.facts(legacy=True)
        self.assertEqual(prior['method'], LEGACY_METHOD)
        self.assertEqual(compare(prior, self.facts(legacy=True))['method'], LEGACY_METHOD)
        with self.assertRaises(ValueError):
            compare(prior, current)

    def test_volatile_cache_contents_are_excluded_but_its_schema_is_checked(self):
        current, legacy = self.facts(), self.facts(legacy=True)
        relation = 'public.adc_shared_cache'
        self.assertEqual(set(current['tables'][relation]), {'schema_sha256'})
        self.driver.execute("""INSERT INTO adc_shared_cache (cache_key, value, expires)
            VALUES (%s,%s,now()+interval '1 minute')""", ('private-recovery-probe', 'synthetic-only-value'))
        self.assertEqual(current, self.facts())
        with self.assertRaises(ValueError):
            compare(legacy, self.facts(legacy=True))
        self.driver.execute('ALTER TABLE adc_shared_cache ADD COLUMN recovery_schema_probe integer')
        self.addCleanup(self.driver.execute, 'ALTER TABLE adc_shared_cache DROP COLUMN recovery_schema_probe')
        with self.assertRaises(ValueError):
            compare(current, self.facts())

    def test_g4_snapshot_reader_checks_objects_with_runtime_storage_settings(self):
        config = connection.settings_dict
        with tempfile.TemporaryDirectory() as directory:
            objects = str(Path(directory).resolve() / 'objects')
            with override_settings(ADC_OBJECT_STORAGE_BACKEND='local_private', ADC_OBJECT_STORAGE_ROOT=objects):
                image = put_bytes('web-login-qr', b'synthetic proof only', 'image/png')
            WebLoginTicket.objects.create(browser_digest='a' * 64, origin='https://synthetic.example.invalid',
                expires_at=timezone.now() + timedelta(minutes=5), storage_key=image.storage_key,
                storage_sha256=image.sha256, storage_size=image.size_bytes)
            env = dict(os.environ, DJANGO_SETTINGS_MODULE='config.settings.g4_maintenance',
                       ADC_G4_MAINTENANCE='1', ADC_DEPLOYMENT_STAGE='staging',
                       ADC_PUBLIC_HOST='synthetic.example.invalid', ADC_TRUST_PROXY_HEADERS='1',
                       ADC_PRIVATE_DB_NETWORK_ACK='1', ADC_DB_SSLMODE='disable',
                       ADC_READ_ONLY='1', DB_HOST=str(config['HOST']), DB_PORT=str(config['PORT']),
                       POSTGRES_DB=str(config['NAME']), POSTGRES_USER='isolated_runtime_fixture',
                       POSTGRES_PASSWORD='synthetic-runtime-password-unused',
                       ADC_DATABASE_OWNER=str(config['USER']), ADC_MIGRATION_PASSWORD=str(config['PASSWORD']),
                       DJANGO_SECRET_KEY='synthetic-recovery-fixture-not-a-deployment-key-2026',
                       ADC_OBJECT_STORAGE_BACKEND='local_private', ADC_OBJECT_STORAGE_ROOT=objects)
            # Existing maintenance continues to reject arbitrary python -c.
            code = (ROOT / 'scripts/recovery_facts.py').read_text()
            process = subprocess.run([sys.executable, '-c', code], cwd=ROOT, env=env,
                                     capture_output=True, check=False, timeout=30)
            self.assertEqual(process.returncode, 0, process.stderr.decode())
            self.assertEqual(json.loads(process.stdout)['facts']['object_manifest']['references'], 1)

    def test_schema_changes_and_removed_table_are_detected(self):
        before = self.facts()
        self.driver.execute('ALTER TABLE public.recovery_probe ADD COLUMN reviewed boolean DEFAULT false')
        with self.assertRaises(ValueError): compare(before, self.facts())
        self.driver.execute('DROP TABLE public.recovery_probe')
        with self.assertRaises(ValueError): compare(before, self.facts())

    def test_exported_snapshot_excludes_concurrent_commit_but_current_read_sees_it(self):
        settings = connection.settings_dict
        params = dict(host=settings['HOST'], port=settings['PORT'], dbname=settings['NAME'],
                      user=settings['USER'], password=settings['PASSWORD'])
        with psycopg.connect(**params) as reader, psycopg.connect(**params) as writer:
            with self.driver.transaction():
                self.driver.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
                before = collect(self.driver)
                snapshot_id = self.driver.execute('SELECT pg_export_snapshot()').fetchone()[0]
                writer.execute('INSERT INTO public.recovery_probe VALUES (2,%s)', (b'concurrent committed CSV',))
                writer.commit()
                reader.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
                from psycopg import sql
                reader.execute(sql.SQL('SET TRANSACTION SNAPSHOT {}').format(sql.Literal(snapshot_id)))
                self.assertEqual(before, collect(reader))
            with self.assertRaises(ValueError): compare(before, self.facts())

    def test_nonpublic_business_tables_prevent_partial_acceptance(self):
        self.driver.execute('CREATE SCHEMA recovery_scope')
        try:
            self.driver.execute('CREATE TABLE recovery_scope.uncovered (id integer)')
            with self.assertRaises(ValueError): self.facts()
        finally:
            self.driver.execute('DROP SCHEMA recovery_scope CASCADE')

    def test_duplicate_rows_change_content_digest(self):
        self.driver.execute('ALTER TABLE public.recovery_probe DROP CONSTRAINT recovery_probe_pkey')
        before = self.facts()['tables']['public.recovery_probe']
        self.driver.execute('INSERT INTO public.recovery_probe SELECT * FROM public.recovery_probe')
        after = self.facts()['tables']['public.recovery_probe']
        self.assertEqual(after['rows'], before['rows'] * 2)
        self.assertNotEqual(before['sha256'], after['sha256'])

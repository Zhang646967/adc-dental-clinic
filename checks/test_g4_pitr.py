"""Configuration and isolation contracts for an encrypted WAL restore."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

from scripts.g4_pitr import (_isolated_files, config_from_file, main, prepare, recovery_plan, target_time,
                             validate_archive, write_private)
from scripts.recovery_facts import LEGACY_METHOD, METHOD


class G4PitrTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.source = self.root / 'primary'
        self.repo = self.root / 'repository'
        self.source.mkdir(mode=0o700)
        self.repo.mkdir(mode=0o700)
        self.secret = self.root / 'cipher'
        self.passphrase = 'fixture-only-xhpuW5YUoG7G8NzDyi9-2026'
        write_private(self.secret, self.passphrase + '\n')
        self.output = self.root / 'profile'
        self.options = dict(primary_dir=self.source, repository=self.repo, cipher_file=self.secret,
                            target_dir=self.output, pgbackrest='/usr/bin/pgbackrest')
        self.config = self.output / 'pgbackrest.conf'
        self.facts = self.root / 'facts.json'
        self.target = self.root / 'isolated'
        self.point = '2026-10-01T12:34:56+08:00'

    def reviewed_facts(self, *, legacy=False):
        table = {'public.pitr_probe': {'rows': 1, 'sha256': 'a' * 64, 'schema_sha256': 'b' * 64}}
        data = {'v': 1 if legacy else 2, 'method': LEGACY_METHOD if legacy else METHOD, 'tables': table}
        if not legacy:
            data['object_manifest'] = {'references': 0, 'sha256': hashlib.sha256().hexdigest()}
        write_private(self.facts, json.dumps(data))
        return data

    def plan(self, **overrides):
        arguments = dict(config=self.config, target_dir=self.target, point=self.point, facts=self.facts,
                         pgbackrest='/usr/bin/pgbackrest', timeline='latest')
        return recovery_plan(**(arguments | overrides))

    def test_encrypted_archive_profile_is_owner_only_and_emits_no_key(self):
        result = prepare(**self.options)
        self.assertEqual(result['archive_timeout_seconds'], 300)
        self.assertNotIn(self.passphrase, json.dumps(result))
        config = self.config.read_text()
        for directive in ('repo1-cipher-type=aes-256-cbc', 'repo1-retention-full=7', 'repo1-retention-archive=7',
                          'log-level-console=off', 'log-level-stderr=off', 'log-level-file=off'):
            self.assertIn(directive, config)
        self.assertEqual(stat.S_IMODE(self.config.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.output.stat().st_mode), 0o700)
        archive = (self.output / 'postgresql-archive.conf').read_text()
        self.assertIn('archive_mode=on\narchive_timeout=300\nwal_level=replica\n', archive)
        self.assertIn("archive_command='/usr/bin/env -i ", archive)
        self.assertIn('archive-push "%p"', archive)
        self.assertNotIn(self.passphrase, archive)
        self.assertEqual(config_from_file(self.config), (self.config, self.source, self.repo))
        self.assertIn(f'--config-include-path={self.output / "include"}',
                      validate_archive(self.config, '/usr/bin/pgbackrest'))

    def test_config_changes_unsafe_paths_and_reused_destination_are_refused(self):
        self.secret.chmod(0o644)
        with self.assertRaises(ValueError):
            prepare(**self.options)
        self.secret.chmod(0o600)
        with self.assertRaises(ValueError):
            prepare(**(self.options | {'target_dir': self.repo / 'bad'}))
        prepare(**self.options)
        self.reviewed_facts()
        with self.assertRaises(ValueError):
            self.plan(target_dir=self.source)
        self.target.symlink_to(self.source)
        with self.assertRaises(ValueError):
            self.plan()
        self.config.write_text(self.config.read_text().replace('archive-async=n', 'archive-async=y'))
        with self.assertRaises(ValueError):
            config_from_file(self.config)

    def test_archive_timeout_and_external_include_overrides_are_refused(self):
        prepare(**self.options)
        archive = self.output / 'postgresql-archive.conf'
        archive.write_text(archive.read_text().replace('archive_timeout=300', 'archive_timeout=900'))
        with self.assertRaises(ValueError):
            validate_archive(self.config, '/usr/bin/pgbackrest')
        write_private(self.output / 'include/extra.conf', '[global]\nrepo1-cipher-type=none\n')
        with self.assertRaises(ValueError):
            config_from_file(self.config)

    def test_time_zone_and_reviewed_facts_are_required(self):
        self.assertEqual(target_time(self.point), '2026-10-01 04:34:56+00:00')
        for bad in ('2026-10-01T04:00:00', "2026-10-01' ;", (datetime.now(timezone.utc) +
                                                            timedelta(days=1)).isoformat()):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                target_time(bad)
        prepare(**self.options)
        self.reviewed_facts(legacy=True)
        with self.assertRaises(ValueError):
            self.plan()

    def test_plan_pins_time_and_pause_without_modifying_source(self):
        prepare(**self.options)
        expected = self.reviewed_facts()
        destination, facts, command, point = self.plan(timeline='2', backup_set='20261001-000000F')
        self.assertEqual((destination, facts, point), (self.target, expected, '2026-10-01 04:34:56+00:00'))
        self.assertEqual(command[0], '/usr/bin/pgbackrest')
        self.assertIn('--type=time', command)
        self.assertIn('--target-timeline=2', command)
        self.assertIn('--target-action=pause', command)
        self.assertIn('--no-delta', command)
        self.assertIn('--no-link-all', command)
        self.assertIn(f'--tablespace-map-all={self.target / "tablespaces"}', command)
        self.assertIn('--set=20261001-000000F', command)
        self.assertFalse(self.target.exists())
        self.assertFalse(list(self.source.iterdir()))
        self.assertNotIn(self.passphrase, ''.join(command))

    def test_reviewed_repository_is_usable_after_primary_disk_loss(self):
        prepare(**self.options)
        self.reviewed_facts()
        self.source.rmdir()
        destination, _, command, _ = self.plan()
        self.assertEqual(destination, self.target)
        self.assertIn(f'--pg1-path={self.target / "data"}', command)
        self.assertFalse(self.source.exists())

    def test_restored_primary_settings_are_replaced_by_private_pause_settings(self):
        prepare(**self.options)
        self.reviewed_facts()
        destination, _, command, point = self.plan()
        destination.mkdir(mode=0o700)
        data = destination / 'data'
        data.mkdir(mode=0o700)
        write_private(data / 'PG_VERSION', '17\n')
        write_private(data / 'recovery.signal', '')
        write_private(data / 'postgresql.auto.conf', "shared_preload_libraries='do_not_load'\n")
        _, socket, config = _isolated_files(destination, command, point, 'latest')
        self.assertEqual(stat.S_IMODE(socket.stat().st_mode), 0o700)
        self.assertEqual((data / 'postgresql.auto.conf').read_text(), '')
        text = config.read_text()
        self.assertIn("listen_addresses=''\narchive_mode=off\nhot_standby=on\n", text)
        self.assertIn("recovery_target_action='pause'", text)
        self.assertIn('archive-get "%f" "%p"', text)
        self.assertNotIn(self.passphrase, text)
        self.assertNotIn('do_not_load', text)

    def test_cli_only_emits_fixed_error_category(self):
        with (patch('scripts.g4_pitr.config_from_file', side_effect=ValueError(self.passphrase)),
              patch('builtins.print') as printer):
            self.assertEqual(main(['validate', '--config', str(self.config)]), 1)
        self.assertNotIn(self.passphrase, str(printer.call_args))

"""Offline preparation contracts; these do not prove public deployment."""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest

from scripts.g4_prepare import OBJECT_STORE_TARGET, PRIVATE_LOG_RELAY, prepare, inspect_bundle, read_env


class G4PreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name) / '.g4'
        self.inputs = dict(host='adc.g4.test', source_commit='a' * 40,
                           app_image='sha256:' + 'b' * 64,
                           db_image='postgres:17@sha256:' + 'c' * 64,
                           nginx_image='nginx:stable-alpine@sha256:' + 'd' * 64)

    def test_runtime_cannot_receive_owner_credentials_and_defaults_read_only(self):
        previous_mask = os.umask(0o077)
        try:
            prepare(self.folder, **self.inputs)
        finally:
            os.umask(previous_mask)
        runtime = read_env(self.folder / 'private/runtime.env')
        owner = read_env(self.folder / 'private/maintenance.env')
        self.assertEqual(runtime['ADC_READ_ONLY'], '1')
        self.assertNotIn('ADC_MIGRATION_PASSWORD', runtime)
        self.assertNotEqual(runtime['POSTGRES_PASSWORD'], owner['ADC_MIGRATION_PASSWORD'])
        self.assertEqual(runtime['AI_MODE'], 'disabled')
        for name in ('acme', 'acme/.well-known', 'acme/.well-known/acme-challenge'):
            self.assertEqual((self.folder / name).stat().st_mode & 0o777, 0o755)
        for name in ('.', 'private', 'tls', 'backups'):
            self.assertEqual((self.folder / name).stat().st_mode & 0o777, 0o700)
        self.assertFalse(inspect_bundle(self.folder)['public_acceptance_executed'])

    def test_course_mode_requires_direct_tls_and_starts_separate_runtime_worker(self):
        plan = prepare(self.folder, **self.inputs, access_mode='course-writable')
        runtime = read_env(self.folder / 'private/runtime.env')
        self.assertEqual(runtime['ADC_READ_ONLY'], '0')
        self.assertEqual(runtime['ADC_DEPLOYMENT_STAGE'], 'production')
        self.assertNotIn('ADC_MIGRATION_PASSWORD', runtime)
        self.assertFalse(plan['read_only'])
        self.assertFalse(inspect_bundle(self.folder)['read_only'])
        compose = (self.folder / 'compose.yaml').read_text()
        self.assertNotIn('profiles: [writer]', compose)
        self.assertIn('notification-worker:', compose)
        self.assertIn('pdf-worker:', compose)
        self.assertTrue(plan['split_pdf_worker'])
        self.assertNotIn('on-failure:5', compose)
        self.assertIn('restart: on-failure\n', compose)
        self.assertFalse(plan['public_acceptance_executed'])

    def test_direct_logging_relay_is_transferred_and_checksummed(self):
        from scripts.g4_remote import Remote

        plan = prepare(self.folder, **self.inputs, access_mode='course-writable')
        relay = self.folder / PRIVATE_LOG_RELAY
        self.assertIn(PRIVATE_LOG_RELAY, plan['file_sha256'])
        self.assertTrue(relay.is_file())
        remote = object.__new__(Remote)
        remote.plan = plan
        self.assertIn(PRIVATE_LOG_RELAY, remote._publish_files())
        relay.write_text(relay.read_text() + '\n# unreviewed change\n')
        with self.assertRaisesRegex(ValueError, 'Prepared public configuration differs'):
            inspect_bundle(self.folder)

    def test_worker_restart_and_observation_contract(self):
        template = Path(__file__).resolve().parents[1] / 'deployment/g4/compose.template.yaml'
        app, services = template.read_text(encoding='utf-8').split('\nservices:\n', 1)
        workers, observer = services.split('\n  notification-worker:\n', 1)[1].split('\n  operations:\n', 1)
        notification, pdf = workers.split('\n  pdf-worker:\n', 1)
        for section, role in ((notification, 'notifications'), (pdf, 'pdf')):
            with self.subTest(role=role):
                self.assertRegex(section, r'(?m)^    restart: on-failure$')
                self.assertNotIn('on-failure:5', section)
                for item in ('<<: *app', 'profiles: [writer]', 'stop_grace_period: 30s',
                             '"worker_observation:/app/operations/worker"', 'command: [python, scripts/g4_worker.py]',
                             'environment: {ADC_WORKER_ROLE: ' + role + '}'):
                    self.assertIn(item, section)
        self.assertIn('cap_drop: [ALL]', app)
        self.assertIn('security_opt: [no-new-privileges:true]', app)
        self.assertIn('worker_observation:/app/operations/worker:ro', observer)

    def test_optional_wechat_secret_requires_private_input_and_stays_out_of_shared_env(self):
        from scripts.g4_prepare import MINI_SECRET_FILE

        secret = self.folder.parent / 'private-token'
        secret.write_text('synthetic-unit-token\n')
        secret.chmod(0o644)
        options = dict(access_mode='course-writable', dataset='course-20',
                       wechat_mini_app_id='wx' + '1' * 16, wechat_mini_secret_file=secret)
        with self.assertRaises(ValueError):
            prepare(self.folder, **self.inputs, **options)
        self.assertFalse(self.folder.exists())
        secret.chmod(0o600)
        prepare(self.folder, **self.inputs, **options)
        inspect_bundle(self.folder)
        self.assertEqual(read_env(self.folder / 'private/runtime.env')['ADC_WECHAT_QR_ENABLED'], '0')
        for name in ('runtime.env', 'maintenance.env', 'database.env'):
            self.assertNotIn('ADC_WECHAT_MINI_APP', (self.folder / 'private' / name).read_text())
        self.assertEqual((self.folder / MINI_SECRET_FILE).read_bytes(), secret.read_bytes())
        self.assertNotIn('synthetic-unit-token', (self.folder / 'compose.yaml').read_text())
        (self.folder / MINI_SECRET_FILE).unlink()
        with self.assertRaises(FileNotFoundError):
            inspect_bundle(self.folder)

    def test_course_role_roster_mount_is_isolated_to_bootstrap_and_web(self):
        from scripts.g4_prepare import COURSE_ROLE_TARGET

        prepare(self.folder, **self.inputs, dataset='course-20', access_mode='course-writable')
        inspect_bundle(self.folder)
        for name in ('runtime.env', 'maintenance.env'):
            values = read_env(self.folder / 'private' / name)
            self.assertEqual(values['ADC_COURSE_ROLE_FILE'], COURSE_ROLE_TARGET + '/roles.json')
        compose = (self.folder / 'compose.yaml').read_text()
        self.assertEqual(compose.count('teacher_roles:'), 3)
        self.assertIn(f'volumes: ["teacher_roles:{COURSE_ROLE_TARGET}"]\n    command: [python, manage.py, bootstrap_course_release]', compose)
        self.assertRegex(compose, rf'(?s)\n  web:\n.*?\n    volumes: \[[^\n]*"teacher_roles:{COURSE_ROLE_TARGET}:ro"')

    def test_course_mode_cannot_enable_mac_tunnel_writes(self):
        with self.assertRaises(ValueError):
            prepare(self.folder, **(self.inputs | dict(
                host='course-demo.trycloudflare.com', http_port=18020,
                mode='mac_tunnel', access_mode='course-writable')))
        self.assertFalse(self.folder.exists())

    def test_teacher_trial_has_explicit_synthetic_writes_and_separate_loopback(self):
        plan=prepare(self.folder,**(self.inputs|dict(host='teacher-course.trycloudflare.com',mode='teacher_tunnel',
            access_mode='course-writable',architecture='arm64',http_port=18191,https_port=18491)))
        runtime=read_env(self.folder/'private/runtime.env')
        self.assertEqual(runtime['ADC_RC_SYNTHETIC'],'1');self.assertEqual(runtime['ADC_TEACHER_TEST_MODE'],'1')
        self.assertEqual(runtime['ADC_SMS_PROVIDER'],'demo');self.assertFalse(inspect_bundle(self.folder)['read_only'])
        self.assertEqual(plan['ports'],[18191]);self.assertIn('operations:',(self.folder/'compose.yaml').read_text())
        self.assertNotIn(PRIVATE_LOG_RELAY, plan['file_sha256'])
        self.assertFalse((self.folder / PRIVATE_LOG_RELAY).exists())

    def test_teacher_trial_cannot_publish_original_local_port(self):
        with self.assertRaises(ValueError):prepare(self.folder,**(self.inputs|dict(host='teacher-course.trycloudflare.com',mode='teacher_tunnel',
            access_mode='course-writable',architecture='arm64',http_port=18000,https_port=18491)))
        self.assertFalse(self.folder.exists())

    def test_teacher_trial_cannot_silently_remove_synthetic_label(self):
        prepare(self.folder,**(self.inputs|dict(host='teacher-course.trycloudflare.com',mode='teacher_tunnel',
            access_mode='course-writable',architecture='arm64',http_port=18191,https_port=18491)))
        path=self.folder/'private/runtime.env';path.write_text(path.read_text().replace('ADC_RC_SYNTHETIC=1','ADC_RC_SYNTHETIC=0'))
        with self.assertRaises(ValueError):inspect_bundle(self.folder)

    def test_access_mode_and_runtime_disagreement_is_refused(self):
        prepare(self.folder, **self.inputs, access_mode='course-writable')
        path = self.folder / 'private/runtime.env'
        path.write_text(path.read_text().replace('ADC_READ_ONLY=0', 'ADC_READ_ONLY=1'))
        with self.assertRaises(ValueError):
            inspect_bundle(self.folder)

    def test_readonly_bundle_cannot_become_writable_by_flipping_env(self):
        prepare(self.folder, **self.inputs)
        path = self.folder / 'private/runtime.env'
        path.write_text(path.read_text().replace('ADC_READ_ONLY=1', 'ADC_READ_ONLY=0'))
        with self.assertRaises(ValueError):
            inspect_bundle(self.folder)

    def test_existing_private_state_is_never_overwritten(self):
        prepare(self.folder, **self.inputs)
        before = (self.folder / 'private/runtime.env').read_bytes()
        with self.assertRaises(ValueError):
            prepare(self.folder, **self.inputs)
        self.assertEqual((self.folder / 'private/runtime.env').read_bytes(), before)

    def test_invalid_host_and_mutable_image_create_no_output(self):
        for update in (dict(host='*'), dict(host='https://adc.g4.test'),
                       dict(app_image='adc:latest'), dict(db_image='postgres:17')):
            with self.subTest(update=update), self.assertRaises(ValueError):
                prepare(self.folder, **(self.inputs | update))
            self.assertFalse(self.folder.exists())

    def test_bad_revision_binding_and_port_collision_refused(self):
        for update in (dict(source_commit='main'), dict(http_port=443, https_port=443), dict(bind_ip='::')):
            with self.subTest(update=update), self.assertRaises(ValueError):
                prepare(self.folder, **(self.inputs | update))
            self.assertFalse(self.folder.exists())

    def test_private_permissions_and_runtime_secret_exposure_refused(self):
        prepare(self.folder, **self.inputs)
        runtime = self.folder / 'private/runtime.env'
        os.chmod(runtime, 0o644)
        with self.assertRaises(ValueError):
            inspect_bundle(self.folder)
        os.chmod(runtime, 0o600)
        runtime.write_text(runtime.read_text() + 'ADC_MIGRATION_PASSWORD=do-not-expose\n')
        with self.assertRaises(ValueError):
            inspect_bundle(self.folder)

    def test_default_binding_is_loopback_and_modified_template_refused(self):
        plan = prepare(self.folder, **self.inputs)
        self.assertEqual(plan['bind_ip'], '127.0.0.1')
        nginx = self.folder / 'nginx.conf'
        nginx.write_text(nginx.read_text() + '\n# unreviewed change\n')
        with self.assertRaises(ValueError):
            inspect_bundle(self.folder)

    def test_rendered_public_database_port_refused(self):
        plan = prepare(self.folder, **self.inputs)
        runtime = read_env(self.folder / 'private/runtime.env')
        doc = {'services': {name: {} for name in ('db', 'schema', 'bootstrap', 'web', 'notification-worker', 'pdf-worker', 'gateway', 'operations')},
               'networks': {'private': {'internal': True}, 'edge': {}}}
        for name in ('web', 'notification-worker', 'pdf-worker', 'operations'):
            doc['services'][name] = {'environment': runtime, 'image': plan['images']['app']}
        doc['services']['notification-worker']['environment'] = runtime | {'ADC_WORKER_ROLE': 'notifications'}
        doc['services']['pdf-worker']['environment'] = runtime | {'ADC_WORKER_ROLE': 'pdf'}
        doc['volumes'] = {'private_objects': {'name': plan['project'] + '_private_objects'}}
        for name in ('web', 'pdf-worker', 'schema'):
            doc['services'][name]['volumes'] = [
                {'type': 'volume', 'source': 'private_objects', 'target': OBJECT_STORE_TARGET},
            ]
        doc['services']['gateway']['ports'] = [{'target': 80, 'published': '80', 'host_ip': '127.0.0.1'},
                                               {'target': 443, 'published': '443', 'host_ip': '127.0.0.1'}]
        rendered = self.folder / 'private/rendered.json'
        rendered.write_text(json.dumps(doc))
        self.assertEqual(inspect_bundle(self.folder, rendered)['configuration_checks'], 'PASS')
        bad = copy.deepcopy(doc)
        bad['services']['gateway']['volumes'] = bad['services']['web']['volumes']
        rendered.write_text(json.dumps(bad))
        with self.assertRaisesRegex(ValueError, 'limited to writers and recovery'):
            inspect_bundle(self.folder, rendered)
        bad = copy.deepcopy(doc)
        bad['volumes']['private_objects']['name'] = 'foreign_private_objects'
        rendered.write_text(json.dumps(bad))
        with self.assertRaisesRegex(ValueError, 'owned by this deployment'):
            inspect_bundle(self.folder, rendered)
        bad = copy.deepcopy(doc)
        bad['services']['pdf-worker']['environment']['ADC_WORKER_ROLE'] = 'notifications'
        rendered.write_text(json.dumps(bad))
        with self.assertRaisesRegex(ValueError, 'Runtime service'):
            inspect_bundle(self.folder, rendered)
        bad = copy.deepcopy(doc)
        bad['services']['db']['ports'] = [{'target': 5432, 'published': '5432'}]
        rendered.write_text(json.dumps(bad))
        with self.assertRaises(ValueError):
            inspect_bundle(self.folder, rendered)
        doc['services']['gateway']['ports'][1]['published'] = '18000'
        rendered.write_text(json.dumps(doc))
        with self.assertRaisesRegex(ValueError, 'reviewed host ports'):
            inspect_bundle(self.folder, rendered)

    def test_rendered_external_network_refused(self):
        prepare(self.folder, **self.inputs)
        rendered = self.folder / 'private/rendered.json'
        doc = {'services': {name: {} for name in ('db', 'schema', 'bootstrap', 'web', 'notification-worker', 'pdf-worker', 'gateway', 'operations')},
               'networks': {'private': {'internal': True, 'external': True}}}
        rendered.write_text(json.dumps(doc))
        with self.assertRaises(ValueError):
            inspect_bundle(self.folder, rendered)

    def test_mac_tunnel_has_one_loopback_origin_and_no_tls_key_mount(self):
        plan = prepare(self.folder, **(self.inputs | dict(host='course-demo.trycloudflare.com',
                       http_port=18020, mode='mac_tunnel')))
        self.assertEqual(plan['ports'], [18020])
        compose = (self.folder / 'compose.yaml').read_text()
        self.assertIn('127.0.0.1:${G4_HTTP_PORT:', compose)
        self.assertNotIn('pdf-worker:', compose)
        self.assertFalse(plan['split_pdf_worker'])
        self.assertFalse(plan['object_storage_volume'])
        self.assertNotIn('./tls:', compose)
        self.assertNotIn('}:443', compose)
        nginx = (self.folder / 'nginx.conf').read_text()
        self.assertIn("if ($http_x_forwarded_proto != 'https')", nginx)
        self.assertTrue(inspect_bundle(self.folder)['read_only'])

    def test_mac_tunnel_refuses_public_binding_original_port_and_unassigned_host(self):
        inputs = self.inputs | dict(host='course-demo.trycloudflare.com', http_port=18020, mode='mac_tunnel')
        for change in (dict(bind_ip='0.0.0.0'), dict(http_port=18000), dict(host='adc.example.com')):
            with self.subTest(change=change), self.assertRaises(ValueError):
                prepare(self.folder, **(inputs | change))
            self.assertFalse(self.folder.exists())

    def test_mac_tunnel_rendered_port_change_refused(self):
        plan = prepare(self.folder, **(self.inputs | dict(host='course-demo.trycloudflare.com',
                       http_port=18020, mode='mac_tunnel')))
        runtime = read_env(self.folder / 'private/runtime.env')
        doc = {'services': {name: {} for name in ('db', 'schema', 'bootstrap', 'web', 'notification-worker', 'gateway', 'operations')},
               'networks': {'private': {'internal': True}, 'edge': {}}}
        for name in ('web', 'notification-worker', 'operations'):
            doc['services'][name] = {'environment': runtime, 'image': plan['images']['app']}
        doc['services']['gateway']['ports'] = [{'target': 80, 'published': '18020', 'host_ip': '127.0.0.1'}]
        rendered = self.folder / 'private/rendered.json'
        rendered.write_text(json.dumps(doc))
        self.assertEqual(inspect_bundle(self.folder, rendered)['configuration_checks'], 'PASS')
        doc['services']['gateway']['ports'][0]['published'] = '18000'
        rendered.write_text(json.dumps(doc))
        with self.assertRaises(ValueError):
            inspect_bundle(self.folder, rendered)

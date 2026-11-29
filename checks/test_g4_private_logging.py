"""Direct HTTPS diagnostics retain only fixed operational metadata."""
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest


G4 = Path(__file__).resolve().parents[1] / 'deployment/g4'
NGINX = G4 / 'nginx.template.conf'
COMPOSE = G4 / 'compose.template.yaml'
RELAY = G4 / 'private-service-logs.sh'


class G4PrivateLoggingTests(unittest.TestCase):
    def test_gateway_keeps_rate_budgets_and_logs_only_approved_fields(self):
        config = NGINX.read_text()
        self.assertIn('zone=adc_total:1m rate=35r/s;', config)
        self.assertIn('zone=adc_general:10m rate=20r/s;', config)
        self.assertIn('zone=adc_login:10m rate=10r/m;', config)
        self.assertIn('error_log /dev/stderr warn;', config)
        self.assertNotIn('error_log /dev/null', config)
        log_format = re.search(r"^log_format adc_safe escape=json '(.*)';$", config, re.MULTILINE)[1]
        self.assertEqual(set(re.findall(r'\$[a-z_0-9]+', log_format)), {
            '$time_iso8601', '$adc_method', '$adc_log_uri', '$status', '$upstream_status',
            '$upstream_response_time', '$request_time', '$ssl_protocol',
        })
        self.assertEqual(set(re.findall(r'"([a-z_]+)":', log_format)), {
            'time', 'method', 'uri', 'status', 'upstream_status',
            'upstream_response_time', 'request_time', 'ssl_protocol',
        })
        self.assertNotRegex(log_format, r'\$(args|query_string|request_uri|http_cookie|http_authorization|remote_addr)\b')
        route_map = config.split('map $uri $adc_log_uri {\n', 1)[1].split('\n}', 1)[0]
        self.assertIn('default /other/;', route_map)
        for line in route_map.splitlines():
            self.assertRegex(line.split()[-1], r'^/[.a-z/0-9-]*;$')
        for line in re.findall(r'^\s+access_log .*?;', config, re.MULTILINE):
            self.assertEqual(line.strip(), 'access_log /dev/stdout adc_safe;')

    def test_database_settings_and_bounded_rotation_cover_all_services(self):
        config = COMPOSE.read_text()
        shared, raw = config.split('\nservices:\n', 1)
        pairs = re.split(r'(?m)^  ([a-z-]+):\n', raw.split('\nvolumes:\n', 1)[0])[1:]
        services = dict(zip(pairs[::2], pairs[1::2], strict=True))
        database, gateway = services['db'], services['gateway']
        for name, value in {'log_min_messages': 'error', 'log_min_error_statement': 'panic',
                            'log_error_verbosity': 'terse', 'log_lock_waits': 'on', 'deadlock_timeout': '1s',
                            'log_min_duration_statement': '-1', 'log_statement': 'none',
                            'log_parameter_max_length': '0', 'log_parameter_max_length_on_error': '0',
                            'logging_collector': 'off'}.items():
            self.assertIn(f'      - {name}={value}\n', database)
        for name, section in [('database', database), ('gateway', gateway)]:
            self.assertIn(f'entrypoint: [/bin/sh, /usr/local/bin/adc-private-logs, {name}]', section)
            self.assertIn('./private-service-logs.sh:/usr/local/bin/adc-private-logs:ro', section)
            self.assertIn('logging: *logs', section)
        self.assertRegex(shared, r'logging: &logs\n    driver: json-file\n    options: \{max-size: "10m", max-file: "3"\}')
        for name in ('web', 'notification-worker', 'pdf-worker', 'operations'):
            self.assertIn('<<: *app', services[name])
            self.assertNotIn('logging:', services[name])
        self.assertIn('logging: {driver: none}', services['bootstrap'])
        self.assertIn('security_opt: [no-new-privileges:true]', shared)
        self.assertIn('cap_drop: [ALL]', shared)
        self.assertIn('private: {internal: true}', config)
        self.assertIn('restart: on-failure', services['notification-worker'])
        self.assertIn('restart: on-failure', services['pdf-worker'])

    def test_relay_forwards_only_constant_categories_and_keeps_exit_status(self):
        marker = 'isolated-private-marker'
        for service, messages, expected in (
            ('gateway', [f'2026/11/29 [error] upstream timed out, client: 192.0.2.1, request: "/{marker}?secret"',
                         f'2026/11/29 [crit] SSL_do_handshake() failed, client: {marker}',
                         f'2026/11/29 [error] no live upstreams, request: "/{marker}"',
                         f'2026/11/29 [error] unknown warning, request: "/{marker}/SSL"'],
             ['upstream_timeout', 'tls_failure', 'upstream_unavailable', 'gateway_diagnostic']),
            ('database', [f'2026-11-29 [78] ERROR: row includes {marker} (deadlock detected)',
                          f'2026-11-29 [78] LOG: process 78 still waiting for ShareLock on {marker}',
                          f'2026-11-29 [78] ERROR: deadlock detected {marker}',
                          f'2026-11-29 [78] DETAIL: conflicting row {marker}',
                          f'2026-11-29 [78] STATEMENT: SELECT {marker}'],
             ['database_error', 'database_lock_wait', 'database_deadlock']),
        ):
            with self.subTest(service=service):
                program = 'import sys; print(sys.argv[1]); print(sys.argv[2], file=sys.stderr); sys.exit(7)'
                output = marker if service == 'database' else 'safe-access-fixture'
                result = subprocess.run(['/bin/sh', str(RELAY), service, sys.executable, '-c', program,
                                         output, '\n'.join(messages)],
                                        capture_output=True, text=True, timeout=5, check=False)
                self.assertEqual(result.returncode, 7)
                self.assertNotIn(marker, result.stdout + result.stderr)
                self.assertNotIn('192.0.2.1', result.stderr)
                self.assertEqual(result.stdout.strip(), 'safe-access-fixture' if service == 'gateway' else '')
                events = [json.loads(line) for line in result.stderr.splitlines()]
                self.assertEqual([entry['event'] for entry in events], [*expected, 'service_exited'])
                for event in events:
                    self.assertEqual(set(event), {'v', 'service', 'severity', 'event'})

    def test_relay_forwards_the_pinned_images_stop_signals(self):
        relay = RELAY.read_text()
        for signal in ('INT', 'QUIT', 'TERM'):
            with self.subTest(signal=signal):
                self.assertIn(f'trap \'kill -{signal} "$child" 2>/dev/null || :\' {signal}', relay)

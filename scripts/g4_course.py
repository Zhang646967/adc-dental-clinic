"""Explicit course deployment/recovery operations; never certify cloud acceptance.

Only a reviewed course-writable .g4 bundle and an explicit local Unix Docker
context are accepted. SSH transfer uses separately pinned host keys. No volume
deletion, restore over existing tables, reseeding, or credential output.
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import http.client
import ipaddress
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import socket
import ssl
import subprocess
import sys
import tarfile
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.g4_prepare import PRIVATE_LOG_RELAY, inspect_bundle, read_env, worker_services
from scripts.g4_mac_demo import atomic_text
from scripts.g4_manifest import source_inventory
from scripts.recovery_receipts import ReceiptBook, artifact, file_digest, validate_target, validate_restore
from scripts.recovery_facts import VOLATILE_TABLES, compare, validate as validate_facts, canonical, fingerprint
from scripts.recovery_snapshot import snapshot
from scripts.recovery_observations import validate as validate_observations, MAX_BYTES as MAX_OBSERVATIONS

BACKUP_NAME = re.compile(r'backup-[0-9]{8}T[0-9]{12}Z-adc_g4_[0-9a-f]{12}\.tar\.age')
RECIPIENT = re.compile(r'age1[0-9a-z]{58}')
MAX_BACKUP_BYTES = 512 * 1024 * 1024
MAX_BACKUP_MEMBERS = 15  # Existing14 plus optional encrypted host-only COS configuration.


def private_file(path):
    path = Path(path).absolute()
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        raise ValueError('Use an owner-only regular private file.')
    return path


def private_directory(path):
    path = Path(path).absolute()
    if path.is_symlink():
        raise ValueError('Private folders cannot be symbolic links.')
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.stat().st_mode & 0o077:
        raise ValueError('Private folders require owner-only access.')
    return path


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def run(command, log, *, input_file=None, output_file=None, timeout=180, allowed_codes=(0,)):
    """Commands are argument arrays; diagnostics stay in a mode-600 private log."""
    result = subprocess.run(command, stdin=None if isinstance(input_file, bytes) else input_file,
                            input=input_file if isinstance(input_file, bytes) else None,
                            stdout=output_file or subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    if result.returncode not in allowed_codes:
        with Path(log).open('ab') as stream:
            os.chmod(log, 0o600)
            stream.write(result.stderr)
        raise RuntimeError('Operation failed; inspect the private operations log.')
    return result.stdout or b''


def docker_command(binary, context, log):
    if not context or not re.fullmatch(r'[a-zA-Z0-9_.-]+', context):
        raise ValueError('Specify one local Docker context.')
    base = [binary, '--context', context]
    endpoint = json.loads(run(base + ['context', 'inspect', context, '--format',
                                     '{{json .Endpoints.docker.Host}}'], log))
    if not isinstance(endpoint, str) or not endpoint.startswith('unix://'):
        raise ValueError('Only an explicit local Unix Docker endpoint is accepted.')
    return base


@contextmanager
def exclusive(path):
    with Path(path).open('a') as stream:
        os.chmod(path, 0o600)
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def build(artifacts, docker, context, architecture, *, source_commit=None):
    artifacts = Path(artifacts).absolute()
    if artifacts.exists():
        raise ValueError('Build artifacts require a new private directory.')
    if architecture not in ('amd64', 'arm64'):
        raise ValueError('Unsupported image architecture.')
    if source_commit is not None and not re.fullmatch('[0-9a-f]{40}', source_commit):
        raise ValueError('Pin the source by its complete Git commit.')
    revision = subprocess.check_output(
        ['git', '-C', str(ROOT), 'rev-parse', '--verify', (source_commit or 'HEAD') + '^{commit}'],
        text=True).strip()
    if source_commit is None and subprocess.check_output(['git', '-C', str(ROOT), 'status', '--porcelain']):
        raise ValueError('Build only an identified clean Git commit.')
    private_directory(artifacts)
    log = artifacts / 'operations.log'
    base = docker_command(docker, context, log)
    source = artifacts / 'source.tar'
    with source.open('xb') as stream:
        os.fchmod(stream.fileno(), 0o600)
        run(['git', '-C', str(ROOT), 'archive', '--format=tar', revision], log, output_file=stream)
    with tempfile.TemporaryDirectory(dir=artifacts) as folder:
        with tarfile.open(source) as archive:
            archive.extractall(folder, filter='data')
        inventory = source_inventory(folder)
        image_file = artifacts / 'image.id'
        run(base + ['build', '--platform', 'linux/' + architecture,
                    '--build-arg', 'ADC_SOURCE_COMMIT=' + revision,
                    '--label', 'org.opencontainers.image.revision=' + revision,
                    '--iidfile', str(image_file), '-f', str(Path(folder) / 'Dockerfile.production'),
                    folder], log, timeout=1800)
    image = image_file.read_text().strip()
    os.chmod(image_file, 0o600)
    image_archive = artifacts / 'application.tar'
    with image_archive.open('xb') as stream:
        os.fchmod(stream.fileno(), 0o600)
        run(base + ['save', image], log, output_file=stream, timeout=600)
    result = {'source_commit': revision, 'architecture': architecture, 'app_image': image,
              'source_sha256': digest(source), 'image_archive_sha256': digest(image_archive),
              'release_inventory': inventory, 'wechat_mini_secret_file': True}
    atomic_text(artifacts / 'build.json', json.dumps(result, indent=2) + '\n')
    return result


class OriginHTTPS(http.client.HTTPSConnection):
    def connect(self):
        raw = socket.create_connection(('127.0.0.1', self.port), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except BaseException:
            raw.close()
            raise


class Course:
    access_mode = 'course-writable'
    db_name = 'adc_rc_demo'

    def __init__(self, bundle, docker='docker', context=None, *, rehearsal=False,
                 architecture='amd64', ca_file=None, resume_additive=False):
        self.bundle = Path(bundle).absolute()
        resume_source = None
        if resume_additive:
            from scripts.g4_release import pending_additive
            operation = pending_additive(self.bundle)
            if operation:
                resume_source = operation['to_source']
        inspect_bundle(self.bundle, resume_source=resume_source)
        self.plan = json.loads((self.bundle / 'plan.json').read_text())
        if (self.plan.get('mode') != 'direct_tls' or self.plan.get('access_mode') != self.access_mode
                or self.plan['read_only']):
            raise ValueError('Use a separate reviewed course-writable direct HTTPS bundle.')
        if self.plan.get('architecture') != architecture:
            raise ValueError('Operation architecture must match the reviewed bundle.')
        if rehearsal:
            if self.plan['bind_ip'] != '127.0.0.1' or 80 in self.plan['ports'] or 443 in self.plan['ports']:
                raise ValueError('Rehearsals require separate IPv4 loopback ports.')
        elif (architecture != 'amd64' or ca_file or self.plan['bind_ip'] != '0.0.0.0'
              or self.plan['ports'] != [80, 443]):
            raise ValueError('Cloud deployment requires amd64 and explicit public ports 80/443.')
        self.rehearsal, self.architecture, self.ca_file = rehearsal, architecture, ca_file
        self.log = self.bundle / 'private/operations.log'
        self.docker = docker_command(docker, context, self.log)
        self.command = self.docker + ['compose', '--env-file', str(self.bundle / 'compose.env'),
                                     '-p', self.plan['project'], '-f', str(self.bundle / 'compose.yaml')]

    def dc(self, *args, **kwargs):
        return run(self.command + list(args), self.log, **kwargs)

    def render(self):
        path = self.bundle / 'private/rendered.json'
        atomic_text(path, self.dc('--profile', 'maintenance', 'config', '--format', 'json').decode())
        inspect_bundle(self.bundle, path)

    def images(self):
        for name, image in self.plan['images'].items():
            # A locally pulled pinned image reports its OS and architecture even
            # on Engine API 1.48, which has no platform switch for image inspect.
            obj = json.loads(run(self.docker + ['image', 'inspect', image], self.log))[0]
            if (obj.get('Os'), obj['Architecture']) != ('linux', self.architecture):
                raise ValueError('Image architecture does not match the selected target.')
            if name == 'app' and ((obj['Config'].get('Labels') or {}).get('org.opencontainers.image.revision')
                                   != self.plan['requested_source_commit']):
                raise ValueError('Application image must identify the reviewed source commit.')

    def tables(self):
        sql = "SELECT count(*) FROM pg_tables WHERE schemaname='public';"
        value = self.dc('exec', '-T', 'db', 'psql', '--no-psqlrc', '-U', 'adc_g4_admin',
                        '-d', self.db_name, '-At', '-c', sql)
        return int(value.strip())

    def start_database(self):
        self.render()
        self.images()
        self.dc('up', '-d', '--wait', '--wait-timeout', '90', 'db', timeout=120)

    def deploy(self):
        from scripts.g4_release import pending_additive
        if pending_additive(self.bundle):
            raise ValueError('Resume the existing additive release before deploying.')
        marker = self.bundle / 'private/deployed.json'
        phase = self.bundle / 'private/deployment-phase.json'
        if marker.exists():
            recorded = json.loads(private_file(marker).read_text())
            if (recorded.get('project') != self.plan['project'] or
                    recorded.get('source_commit') != self.plan['requested_source_commit']):
                raise ValueError('Recorded deployment identity differs.')
            self.render()
            self.images()
            return self.status()
        if phase.exists():
            recorded = json.loads(private_file(phase).read_text())
            if (recorded.get('project') == self.plan['project'] and
                    recorded.get('source_commit') == self.plan['requested_source_commit'] and
                    recorded.get('phase') == 'BOOTSTRAP_STARTED' and self.plan.get('dataset') == 'course-20'):
                # An SSH/client disconnect can lose the final response after a
                # successful initializer. Read its immutable completion event;
                # never run the seed again to infer whether it completed.
                credentials = private_file(self.bundle / 'private/demo-credentials.txt')
                if not credentials.stat().st_size:
                    raise ValueError('Private initial credentials are missing; preserve initialization progress.')
                result = json.loads(self.dc('--profile', 'maintenance', 'run', '--rm', '--no-deps', 'bootstrap',
                    'python', 'manage.py', 'bootstrap_course_release', '--status-only', timeout=30))
                if result.get('status') != 'ALREADY_PREPARED':
                    raise ValueError('Course initialization completion has not been verified.')
                recorded['phase'] = 'BOOTSTRAP_COMPLETE'
                atomic_text(phase, json.dumps(recorded) + '\n')
            if (recorded.get('project') != self.plan['project'] or
                    recorded.get('source_commit') != self.plan['requested_source_commit'] or
                    recorded.get('phase') != 'BOOTSTRAP_COMPLETE'):
                raise ValueError('Interrupted initialization requires diagnosis; never reseed implicitly.')
            self.render()
            self.images()
            self.start_runtime()
            atomic_text(marker, json.dumps(recorded | {'fresh_seed': True}) + '\n')
            return self.status()
        self.start_database()
        if self.tables():
            raise ValueError('Fresh deployment refused: existing tables; never migrate or reseed them implicitly.')
        identity = {'project': self.plan['project'], 'source_commit': self.plan['requested_source_commit']}
        atomic_text(phase, json.dumps(identity | {'phase': 'SCHEMA_STARTED'}) + '\n')
        self.dc('--profile', 'maintenance', 'run', '--rm', 'schema', timeout=300)
        atomic_text(phase, json.dumps(identity | {'phase': 'BOOTSTRAP_STARTED'}) + '\n')
        credentials = self.bundle / 'private/demo-credentials.txt'
        with credentials.open('xb') as stream:
            os.fchmod(stream.fileno(), 0o600)
            self.dc('--profile', 'maintenance', 'run', '--rm', 'bootstrap', output_file=stream,
                    timeout=900 if self.plan.get('dataset') == 'course-20' else 180)
        atomic_text(phase, json.dumps(identity | {'phase': 'BOOTSTRAP_COMPLETE'}) + '\n')
        self.start_runtime()
        atomic_text(marker, json.dumps({'project': self.plan['project'],
                    'source_commit': self.plan['requested_source_commit'], 'fresh_seed': True}) + '\n')
        return self.status()

    def start_runtime(self):
        self.dc('up', '-d', '--wait', '--wait-timeout', '120',
                'web', *worker_services(self.plan), 'gateway',
                *(['operations'] if self.plan.get('operations_schema') == 1 else []), timeout=180)
        if self.dc('exec', '-T', 'web', 'id', '-u').strip() != b'10001':
            raise ValueError('Runtime application must use UID 10001.')
        self.dc('exec', '-T', 'web', 'python', 'manage.py', 'check_runtime_role')
        if self.access_mode == 'clinic-writable':
            return
        atomic_text(self.bundle / 'private/COURSE_ACCESS.md',
                    '# ADC 系统访问说明\n\n'
                    'Staff login: https://' + self.plan['host'] + '/accounts/login/\n\n'
                    'Patient login: https://' + self.plan['host'] + '/portal/login/\n\n'
                    'Assigned synthetic accounts: private demo-credentials.txt.\n'
                    'Change passwords before account handover. Roles and clinics remain separate.\n'
                    'Deployment and verified public access: docs/SERVER_DEPLOYMENT_PLAN.md and README.md.\n'
                    'This private installation receipt is not a public-cloud acceptance record.\n')

    def status(self):
        self.render()
        raw = self.dc('ps', '--all', '--format', 'json').decode().strip()
        try:
            rows = json.loads(raw or '[]')
        except json.JSONDecodeError:
            rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
        if isinstance(rows, dict):
            rows = [rows]
        runtime = ('db', 'web', *worker_services(self.plan), 'gateway')
        states = {r['Service']: {'state': r.get('State'), 'health': r.get('Health')}
                  for r in rows if r['Service'] in runtime}
        ready = all(states.get(s, {}).get('state') == 'running' for s in runtime)
        ready = ready and all(states.get(s, {}).get('health') == 'healthy'
                              for s in ('db', 'web', 'gateway'))
        tls = False
        try:
            ctx = ssl.create_default_context(cafile=self.ca_file)
            conn = OriginHTTPS(self.plan['host'], self.plan['ports'][1], context=ctx, timeout=10)
            try:
                conn.request('GET', '/health/', headers={'Host': self.plan['host']})
                reply = conn.getresponse()
                tls = reply.status == 200 and json.loads(reply.read(4096)).get('status') == 'ok'
            finally:
                conn.close()
        except (OSError, ValueError, http.client.HTTPException):
            pass
        copies = backup_inventory(self.bundle / 'backups', self.plan['project'])
        release = {'state': 'UNKNOWN'}
        try:
            release = json.loads(self.dc('exec', '-T', 'web', 'python', 'manage.py', 'course_release_status', timeout=20))
        except (OSError, ValueError, RuntimeError):
            pass
        # Old accepted images expose counts; current images additionally compare
        # the exact set. Missing or mismatched database metadata is never ready.
        database_matches = (release.get('source_commit') == self.plan['requested_source_commit']
                            and release.get('migration_files', 0) > 0
                            and release.get('migration_files') == release.get('applied_application_migrations')
                            and release.get('schema_matches_source', True) is True)
        ready = ready and database_matches
        observed = {'state': 'UNKNOWN'}
        try:
            identifier = self.dc('ps', '-q', 'web').decode().strip()
            if re.fullmatch('[0-9a-f]{12,64}', identifier):
                container = json.loads(run(self.docker + ['inspect', identifier], self.log))[0]
                actual_source = container['Config'].get('Labels', {}).get('org.opencontainers.image.revision')
                expected = json.loads(run(self.docker + ['image', 'inspect', self.plan['images']['app']], self.log))[0]['Id']
                observed = {'source_commit': actual_source, 'image': container['Image'],
                            'matches_plan': container['Image'] == expected and actual_source == self.plan['requested_source_commit']}
                ready = ready and observed['matches_plan']
        except (OSError, ValueError, RuntimeError):
            ready = False
        from scripts.g4_offsite import offsite_status
        try:
            observation = self.operations()
        except (OSError, ValueError, RuntimeError):
            observation = {'state': 'UNKNOWN', 'code': 3, 'reason': 'OBSERVER_UNAVAILABLE'}
        from scripts.g4_release import pending_additive
        operation = pending_additive(self.bundle)
        ready = ready and observed.get('matches_plan', False)
        return {'status': 'ORIGIN_READY' if ready and tls else 'DEGRADED',
                'project': self.plan['project'], 'source_commit': self.plan['requested_source_commit'],
                'controller_source_commit': self.plan.get('controller_source_commit',
                    self.plan.get('initial_source_commit', self.plan['requested_source_commit'])),
                'rehearsal': self.rehearsal, 'read_only': False, 'services': states,
                'origin_trusted_https': tls, 'public_acceptance_executed': False,
                'course_online_readiness': 'NOT_RUN', 'last_server_backup': copies[-1]['created_at'] if copies else None,
                'observed_application': observed, 'database_release': release,
                'database_matches_release': database_matches,
                'additive_operation': operation['status'] if operation else None,
                'operations': observation, 'offsite_backup': offsite_status(self.bundle)}

    def upgrade(self, artifacts, recipient_file, expected_current, age='age', *, allow_additive=False):
        from scripts.g4_release import change_release
        return change_release(self, artifacts=artifacts, recipient_file=recipient_file,
                              expected_current=expected_current, age=age, allow_additive=allow_additive)

    def rollback(self, source, recipient_file, expected_current, age='age'):
        from scripts.g4_release import change_release
        return change_release(self, to_source=source, recipient_file=recipient_file,
                              expected_current=expected_current, age=age)

    def operations(self):
        if self.plan.get('operations_schema') != 1:
            return {'v':1,'state':'UNKNOWN','code':3,'reason':'OBSERVATION_NOT_INSTALLED'}
        raw = run(self.command + ['exec','-T','web','python','manage.py','operations_status'],
                  self.log, timeout=20, allowed_codes=(0,1,2,3))
        result = json.loads(raw)
        if result.get('state') not in ('HEALTHY','WARNING','CRITICAL','UNKNOWN'):
            raise ValueError('Invalid private condition result.')
        return result

    def backup(self, recipient_file, age='age'):
        from scripts.host_events import backup_event
        try:
            result = self._backup(recipient_file, age)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, tarfile.TarError):
            backup_event(self.bundle, self.plan['project'], self.plan['requested_source_commit'], False)
            raise
        result['host_event'] = backup_event(self.bundle, self.plan['project'],
                                           self.plan['requested_source_commit'], True)
        config = self.bundle / 'private/offsite.json'
        if config.exists():
            interpreter = self.bundle.parent / 'operations-venv/bin/python'
            if not interpreter.is_file():
                raise RuntimeError('The private host COS adapter has not been installed.')
            result['off_host_copy'] = json.loads(run([str(interpreter), str(ROOT / 'scripts/g4_offsite.py'),
                '--config', str(config), 'upload', '--bundle', str(self.bundle),
                '--backup-name', result['name']], self.log, timeout=600))
        return result

    def _backup(self, recipient_file, age='age'):
        recipient = private_file(recipient_file).read_text().strip()
        if not RECIPIENT.fullmatch(recipient):
            raise ValueError('Use one age X25519 public recipient; private keys stay on the Mac.')
        folder = private_directory(self.bundle / 'backups')
        with exclusive(folder / '.backup.lock'), tempfile.TemporaryDirectory(dir=folder) as temporary:
            book = ReceiptBook(folder / 'recovery', self.plan['project'])
            book.load()  # Refuse corrupt/foreign receipts before changing any archive.
            started = datetime.now(timezone.utc)
            name = 'backup-' + started.strftime('%Y%m%dT%H%M%S%fZ') + '-' + self.plan['project'] + '.tar.age'
            temporary = Path(temporary)
            dump = temporary / 'database.dump'
            database_identity = self.database_identity()
            omit_ephemeral = ''.join(' --exclude-table-data=' + name for name in VOLATILE_TABLES)
            with snapshot(self.reader_command(), self.log) as captured:
                with dump.open('xb') as stream:
                    os.fchmod(stream.fileno(), 0o600)
                    self.dc('exec', '-T', 'db', 'sh', '-c',
                            'PGPASSWORD="$G4_OWNER_DB_PASSWORD" exec pg_dump -h 127.0.0.1 -U adc_g4_owner '
                            '-d "$POSTGRES_DB" -Fc --no-owner --no-privileges --snapshot="$1"' + omit_ephemeral,
                            'recovery-dump', captured['snapshot'], output_file=stream, timeout=600)
                atomic_text(temporary / 'facts.json', canonical(captured['facts']).decode() + '\n')
            observations = self.observations()
            atomic_text(temporary / 'observations.json', canonical(observations).decode() + '\n')
            if dump.stat().st_size > MAX_BACKUP_BYTES:
                raise ValueError('Backup exceeds the bounded course dataset; preserve state and review capacity.')
            files = {'database.dump': dump, 'facts.json': temporary / 'facts.json',
                     'observations.json': temporary / 'observations.json', 'plan.json': self.bundle / 'plan.json',
                     'runtime.env': self.bundle / 'private/runtime.env',
                     'maintenance.env': self.bundle / 'private/maintenance.env',
                     'database.env': self.bundle / 'private/database.env',
                     'compose.yaml': self.bundle / 'compose.yaml', 'compose.env': self.bundle / 'compose.env',
                     'nginx.conf': self.bundle / 'nginx.conf', 'init-db.sh': self.bundle / 'init-db.sh'}
            if PRIVATE_LOG_RELAY in self.plan['file_sha256']:
                files[PRIVATE_LOG_RELAY] = self.bundle / PRIVATE_LOG_RELAY
            for private_name in ('demo-credentials.txt', 'COURSE_ACCESS.md', 'offsite.json'):
                path = self.bundle / 'private' / private_name
                if path.exists():
                    files[private_name] = private_file(path)
            meta = {'format': 2, 'project': self.plan['project'], 'server_major': 17,
                    'source_commit': self.plan['requested_source_commit'], 'images': self.plan['images'],
                    'database_identity': database_identity,
                    'facts_sha256': fingerprint(captured['facts']),
                    'snapshot_method': 'EXPORTED_REPEATABLE_READ',
                    # The dump snapshot begins after this instant; using the start
                    # gives a conservative age, never an artificially recent RPO.
                    'created_at': started.isoformat(),
                    'recovery_point_basis': 'BACKUP_START_CONSERVATIVE',
                    'completed_at': datetime.now(timezone.utc).isoformat(),
                    'files': {key: {'sha256': digest(value), 'size': value.stat().st_size}
                              for key, value in files.items()}}
            if self.access_mode == 'clinic-writable':
                meta['installation_profile'] = 'clinic-writable'
            atomic_text(temporary / 'archive.json', json.dumps(meta, indent=2) + '\n')
            archive_path = temporary / 'backup.tar'
            with tarfile.open(archive_path, 'w') as archive:
                for key, value in files.items():
                    archive.add(value, arcname=key, recursive=False)
                archive.add(temporary / 'archive.json', arcname='archive.json', recursive=False)
            pending = temporary / name
            run([age, '-r', recipient, '-o', str(pending), str(archive_path)], self.log, timeout=120)
            os.chmod(pending, 0o600)
            os.replace(pending, folder / name)
            record = {'name': name, 'project': self.plan['project'], 'created_at': meta['created_at'],
                      'size': (folder / name).stat().st_size, 'sha256': digest(folder / name),
                      'source_commit': meta['source_commit'], 'app_image': meta['images']['app']}
            atomic_text(folder / (name + '.json'), json.dumps(record) + '\n')
            book.record('created', artifact(meta, record))
            prune_backups(folder, self.plan['project'], 7)
        return {'status': 'SERVER_BACKUP_CREATED', 'name': name, 'sha256': record['sha256'],
                'off_host_copy': 'NOT_CHECKED'}

    def recovery_status(self):
        folder = self.bundle / 'backups'
        return ReceiptBook(folder / 'recovery', self.plan['project']).status(
            self.plan['requested_source_commit'], self.plan['images']['app'], folder, mode='server')

    def restore(self, encrypted, identity, age='age', *, schema_mode='pg-dump',
                expected_source=None, expected_sha256=None):
        encrypted, identity = private_file(encrypted), private_file(identity)
        with exclusive(self.bundle / 'private/release.lock'), tempfile.TemporaryDirectory(dir=self.bundle / 'private') as temporary:
            temporary = Path(temporary)
            cipher_sha, key_sha = file_digest(encrypted), file_digest(identity)
            if self.access_mode == 'clinic-writable' and not (
                    re.fullmatch(r'adc_g4_[0-9a-f]{12}', expected_source or '') and cipher_sha == expected_sha256):
                raise ValueError('Pin the institution source and ciphertext digest from the custody record.')
            meta = decrypt_backup(encrypted, identity, temporary, self.log, age)
            if expected_source is not None and meta['project'] != expected_source:
                raise ValueError('The backup belongs to a different institution installation.')
            if meta['project'] == self.plan['project']:
                raise ValueError('Restore requires a different project.')
            if meta['source_commit'] != self.plan['requested_source_commit'] or meta['images']['app'] != self.plan['images']['app']:
                raise ValueError('Restore only into the matching reviewed application image/schema.')
            fact, book = None, None
            if meta.get('format') == 2:
                row = dict(name=encrypted.name, project=meta['project'], created_at=meta['created_at'],
                           size=encrypted.stat().st_size, sha256=cipher_sha)
                fact = artifact(meta, row)
                book = ReceiptBook(encrypted.parent / 'recovery', meta['project'])
                book.load()
            if file_digest(encrypted) != cipher_sha or file_digest(identity) != key_sha:
                raise ValueError('Recovery archive or key changed during authentication.')
            result = self._restore_decrypted(temporary / 'database.dump', meta, schema_mode=schema_mode)
            if result['business_comparison'] == 'PASSED':
                if file_digest(encrypted) != cipher_sha or file_digest(identity) != key_sha:
                    raise ValueError('Recovery archive or current key changed during restoration.')
                book.record('restored', fact, key_sha256=key_sha, restore=result['restore'])
            return result

    def reader_command(self):
        return self.command + ['--profile', 'maintenance', 'run', '--rm', '-T', '--no-deps', 'schema']

    def database_identity(self):
        identifier = self.dc('ps', '-q', 'db').decode().strip()
        if not re.fullmatch(r'[0-9a-f]{12,64}', identifier):
            raise ValueError('Identify one running target database.')
        obj = json.loads(run(self.docker + ['inspect', identifier], self.log))[0]
        if (not obj['State']['Running'] or obj['Config']['Labels'].get('com.docker.compose.project') != self.plan['project'] or
                obj['Config']['Labels'].get('com.docker.compose.service') != 'db'):
            raise ValueError('Database container identity differs.')
        mounts = [m for m in obj['Mounts'] if m['Destination'] == '/var/lib/postgresql/data']
        if len(mounts) != 1 or mounts[0]['Type'] != 'volume' or mounts[0]['Name'] != self.plan['project'] + '_data':
            raise ValueError('Database must use its own identified project volume.')
        volume = json.loads(run(self.docker + ['volume', 'inspect', mounts[0]['Name']], self.log))[0]
        if (volume.get('Labels') or {}).get('com.docker.compose.project') != self.plan['project']:
            raise ValueError('Database volume ownership differs.')
        engine = run(self.docker + ['info', '--format', '{{.ID}}'], self.log).strip()
        if not engine:
            raise ValueError('Docker engine identity is required.')
        result = dict(project=self.plan['project'], container_id=obj['Id'], volume=mounts[0]['Name'],
                      engine_sha256=hashlib.sha256(engine).hexdigest(), volume_created_at=volume['CreatedAt'])
        validate_target(result)
        return result

    def observations(self):
        mounts = []
        for volume, directory in (('monitor_observation', 'monitor'), ('worker_observation', 'worker')):
            name = self.plan['project'] + '_' + volume
            obj = json.loads(run(self.docker + ['volume', 'inspect', name], self.log))[0]
            if (obj.get('Labels') or {}).get('com.docker.compose.project') != self.plan['project']:
                raise ValueError('Operational volume identity differs.')
            mounts += ['-v', name + ':/snapshot/' + directory + ':ro']
        code = Path(__file__).with_name('recovery_observations.py').read_text()
        raw = self.dc('--profile', 'maintenance', 'run', '--rm', '-T', '--no-deps',
                      *mounts, 'schema', 'python', '-c', code, timeout=60)
        if len(raw) > MAX_OBSERVATIONS:
            raise ValueError('Operational observations exceed the backup bound.')
        return validate_observations(json.loads(raw))

    def restore_decrypted(self, dump, meta, *, schema_mode='pg-dump'):
        with exclusive(self.bundle / 'private/release.lock'):
            return self._restore_decrypted(dump, meta, schema_mode=schema_mode)

    def _restore_decrypted(self, dump, meta, *, schema_mode):
        # A Mac operator can transfer a verified dump through pinned SSH without
        # ever uploading the private decryption key. Its checksum remains bound
        # to the decrypted archive manifest.
        if meta.get('installation_profile', 'course-writable') != self.access_mode:
            raise ValueError('Source and target installation profiles differ.')
        if schema_mode not in ('pg-dump', 'migration-built'):
            raise ValueError('Unknown recovery schema mode.')
        if schema_mode == 'migration-built' and meta.get('format') != 2:
            raise ValueError('Migration-built recovery requires authenticated database facts.')
        dump = private_file(dump)
        if (meta.get('server_major') != 17 or meta.get('project') == self.plan['project'] or
                meta.get('source_commit') != self.plan['requested_source_commit'] or
                meta['images']['app'] != self.plan['images']['app'] or
                meta['files']['database.dump']['sha256'] != digest(dump) or
                meta['files']['database.dump']['size'] != dump.stat().st_size):
            raise ValueError('Verified recovery dump does not match the target contract.')
        if any((self.bundle / 'private' / name).exists()
               for name in ('deployed.json', 'deployment-phase.json')):
            raise ValueError('Restore requires a new project with no deployment history.')
        self.start_database()
        started = time.monotonic()  # Replacement database/image environment is now ready.
        if self.tables() or set(self.dc('ps', '--status', 'running', '--services').decode().split()) - {'db'}:
            raise ValueError('Restore requires an empty target and stopped application writers.')
        target = self.database_identity()
        expected = None
        if meta.get('format') == 2:
            validate_target(meta['database_identity'])
            if (meta['database_identity']['project'] != meta['project'] or
                    (meta['database_identity']['engine_sha256'], meta['database_identity']['volume']) ==
                    (target['engine_sha256'], target['volume'])):
                raise ValueError('Restore source and target storage must be independent.')
            for name in ('facts.json', 'observations.json'):
                path = private_file(dump.parent / name)
                if path.stat().st_size != meta['files'][name]['size'] or digest(path) != meta['files'][name]['sha256']:
                    raise ValueError('Recovery comparison material differs.')
            expected = validate_facts(json.loads((dump.parent / 'facts.json').read_text()))
            if fingerprint(expected) != meta['facts_sha256'] or meta['snapshot_method'] != 'EXPORTED_REPEATABLE_READ':
                raise ValueError('Recovery facts do not bind an exported snapshot.')
            observations = validate_observations(json.loads((dump.parent / 'observations.json').read_text()))
        facts_options = ['--legacy'] if expected and expected['v'] == 1 else []
        restore_command = ('PGPASSWORD="$G4_OWNER_DB_PASSWORD" exec pg_restore -h 127.0.0.1 -U adc_g4_owner '
                           '-d "$POSTGRES_DB" --no-owner --no-privileges --single-transaction --exit-on-error')
        if schema_mode == 'migration-built':
            self.dc('--profile', 'maintenance', 'run', '--rm', 'schema', timeout=300)
            code = Path(__file__).with_name('recovery_facts.py').read_text()
            built = json.loads(run(self.reader_command() + ['python', '-c', code] + facts_options,
                                   self.log, timeout=180))['facts']
            validate_facts(built)
            if ({n: f['schema_sha256'] for n, f in expected['tables'].items()} !=
                    {n: f['schema_sha256'] for n, f in built['tables'].items()}):
                raise ValueError('Migration-built schema differs from the backup; data was not imported.')
            if (self.database_identity() != target or
                    set(self.dc('ps', '--status', 'running', '--services').decode().split()) - {'db'}):
                raise ValueError('Restore target storage or stopped-writer state changed before import.')
            # Only this new, already-proven-empty target is modified. Initial
            # migration rows are replaced by the authenticated snapshot too.
            truncate = ("DO $$ DECLARE names text; BEGIN SELECT string_agg(format('%I.%I',schemaname,tablename),',') "
                        "INTO names FROM pg_tables WHERE schemaname='public'; EXECUTE 'TRUNCATE '||names||' CASCADE'; END $$;")
            self.dc('exec', '-T', 'db', 'psql', '-U', 'adc_g4_admin', '-d', self.db_name,
                    '-v', 'ON_ERROR_STOP=1', '-c', truncate, timeout=60)
            restore_command = ('PGPASSWORD="$POSTGRES_PASSWORD" exec pg_restore -h 127.0.0.1 -U adc_g4_admin '
                               '-d "$POSTGRES_DB" --data-only --disable-triggers --no-owner --no-privileges '
                               '--single-transaction --exit-on-error')
        with dump.open('rb') as stream:
            self.dc('exec', '-T', 'db', 'sh', '-c', restore_command, input_file=stream, timeout=600)
        self.dc('--profile', 'maintenance', 'run', '--rm', 'schema', timeout=300)
        proof = None
        if expected is not None:
            code = Path(__file__).with_name('recovery_facts.py').read_text()
            actual = json.loads(run(self.reader_command() + ['python', '-c', code] + facts_options,
                                    self.log, timeout=180))['facts']
            comparison = compare(expected, actual)
            proof = {'v': 1, 'target': target, 'comparison': comparison,
                     'elapsed_ms': round((time.monotonic() - started) * 1000),
                     'completed_at': datetime.now(timezone.utc).isoformat()}
            validate_restore(proof, meta['project'])
            # Historical source observations must not overwrite a new instance's
            # heartbeat/clock/identity or make the new collector look healthy.
            atomic_text(self.bundle / 'private/recovered-observations.json', canonical(observations).decode() + '\n')
        # Compare retained evidence first, then invalidate uncompleted restored logins.
        self.dc('--profile', 'maintenance', 'run', '--rm', 'schema',
                'python', 'manage.py', 'invalidate_auth_challenges', timeout=60)
        self.start_runtime()
        if proof is not None:
            proof.update(elapsed_ms=round((time.monotonic() - started) * 1000),
                         completed_at=datetime.now(timezone.utc).isoformat())
            validate_restore(proof, meta['project'])
            atomic_text(self.bundle / 'private/restore-comparison.json', json.dumps(proof, indent=2) + '\n')
        atomic_text(self.bundle / 'private/deployed.json', json.dumps({
            'project': self.plan['project'], 'source_commit': self.plan['requested_source_commit'],
            'fresh_seed': False, 'restored_from': meta['project']}) + '\n')
        return {'status': 'INDEPENDENT_RESTORE_COMPLETED', 'source_project': meta['project'],
                'target_project': self.plan['project'], 'business_comparison': 'PASSED' if proof else 'REQUIRED',
                'restore': proof, 'historical_observations': 'RETAINED_NOT_REPLAYED' if proof else 'NOT_IN_LEGACY_ARCHIVE',
                'public_acceptance_executed': False}

    def tls(self, public_ip, certbot='certbot'):
        if self.rehearsal or self.plan['ports'] != [80, 443]:
            raise ValueError('Public certificate issuance is unavailable in a local rehearsal.')
        verify_public_dns(self.plan['host'], public_ip)
        if self.dc('ps', '--status', 'running', '-q', 'gateway').strip():
            raise ValueError('Initial challenge listener requires the gateway to be stopped.')
        challenge = self.bundle / 'private/http-challenge.conf'
        atomic_text(challenge, 'server { listen 80 default_server; server_name _; return 444; }\n'
                    'server { listen 80; server_name ' + self.plan['host'] + '; '
                    'location ^~ /.well-known/acme-challenge/ { root /srv/acme; } '
                    'location / { return 404; } }\n')
        cid = run(self.docker + ['run', '-d', '--rm', '--label', 'adc.course.project=' + self.plan['project'],
                  '-p', '0.0.0.0:80:80', '-v', str(challenge) + ':/etc/nginx/conf.d/default.conf:ro',
                  '-v', str(self.bundle / 'acme') + ':/srv/acme:ro', self.plan['images']['nginx']], self.log).decode().strip()
        try:
            run(self.certbot_command(certbot) + ['certonly', '--non-interactive', '--agree-tos',
                '--register-unsafely-without-email', '--webroot', '-w', str(self.bundle / 'acme'),
                '-d', self.plan['host'], '--cert-name', self.plan['project']], self.log, timeout=180)
            self.copy_certificate()
        finally:
            run(self.docker + ['stop', cid], self.log, timeout=30)
        return {'status': 'CERTIFICATE_ISSUED', 'public_acceptance_executed': False}

    def certbot_command(self, binary):
        return [binary, '--config-dir', str(self.bundle / 'private/certbot'),
                '--work-dir', str(self.bundle / 'private/certbot-work'),
                '--logs-dir', str(self.bundle / 'private/certbot-logs')]

    def copy_certificate(self):
        source = self.bundle / 'private/certbot/live' / self.plan['project']
        for name in ('fullchain.pem', 'privkey.pem'):
            atomic_text(self.bundle / 'tls' / name, (source / name).read_text())

    def renew(self, certbot='certbot', dry_run=False):
        if self.rehearsal:
            raise ValueError('Rehearsal certificates are never renewed against the public CA.')
        run(self.certbot_command(certbot) + ['renew', '--non-interactive', '--cert-name', self.plan['project']]
            + (['--dry-run'] if dry_run else []), self.log, timeout=300)
        previous = {n: (self.bundle / 'tls' / n).read_text() for n in ('fullchain.pem', 'privkey.pem')}
        try:
            if not dry_run:
                self.copy_certificate()
            self.dc('exec', '-T', 'gateway', 'nginx', '-t')
            self.dc('exec', '-T', 'gateway', 'nginx', '-s', 'reload')
        except BaseException:
            for name, value in previous.items():
                atomic_text(self.bundle / 'tls' / name, value)
            raise
        return {'status': 'RENEWAL_DRY_RUN_PASS' if dry_run else 'CERTIFICATE_RENEWAL_CHECKED',
                'public_acceptance_executed': False}

    def install_jobs(self, recipient_file):
        if self.rehearsal or sys.platform != 'linux' or os.geteuid() != 0:
            raise ValueError('Install server jobs only as root on the dedicated cloud host.')
        recipient = private_file(recipient_file).read_text().strip()
        if not RECIPIENT.fullmatch(recipient):
            raise ValueError('Invalid backup recipient.')
        destination = self.bundle / 'private/backup-recipient.txt'
        atomic_text(destination, recipient + '\n')
        base = [sys.executable, str(ROOT / 'scripts/g4_course.py'), '--output', str(self.bundle),
                '--docker', self.docker[0], '--context', self.docker[2]]
        # Systemd escaping differs from shell escaping: use simple, absolute,
        # whitespace-free owned deployment paths, and forbid specifiers.
        if any(not re.fullmatch(r'[a-zA-Z0-9_./-]+', part) for part in base):
            raise ValueError('Server unit arguments require simple absolute paths.')
        units = Path('/etc/systemd/system')
        for name, schedule, command in (
                ('backup', 'daily', base + ['backup', '--recipient-file', str(destination)]),
                ('renew', '*-*-* 00,12:00:00', base + ['renew-tls'])):
            stem = self.plan['project'] + '-' + name
            service = '[Unit]\nDescription=ADC course ' + name + '\nAfter=docker.service network-online.target\n' + (
                '[Service]\nType=oneshot\nUMask=0077\nExecStart=' + ' '.join(command) + '\n')
            timer = '[Unit]\nDescription=ADC course ' + name + ' timer\n[Timer]\nOnCalendar=' + (
                schedule + '\nPersistent=true\n[Install]\nWantedBy=timers.target\n')
            for suffix, contents in (('.service', service), ('.timer', timer)):
                path = units / (stem + suffix)
                if path.exists() and path.read_text() != contents:
                    raise ValueError('Existing server unit differs; preserve and review it.')
                atomic_text(path, contents)
            run(['systemctl', 'daemon-reload'], self.log)
            run(['systemctl', 'enable', '--now', stem + '.timer'], self.log)
        run(['systemctl', 'enable', 'docker.service'], self.log)
        return {'status': 'SERVER_TIMERS_INSTALLED', 'backup': 'daily', 'renewal': 'twice_daily',
                'off_host_copy': 'Mac synchronization still required'}


def verify_public_dns(host, public_ip):
    address = ipaddress.IPv4Address(public_ip)
    if not address.is_global:
        raise ValueError('An explicit global server IPv4 address is required.')
    addresses = {r[4][0] for r in socket.getaddrinfo(host, 80, socket.AF_INET)}
    if addresses != {str(address)}:
        raise ValueError('Actual hostname A records must resolve to this server.')
    try:
        ipv6 = socket.getaddrinfo(host, 80, socket.AF_INET6)
    except socket.gaierror as exc:
        if exc.errno not in (socket.EAI_NONAME, socket.EAI_NODATA):
            raise
        ipv6 = []
    if ipv6:
        raise ValueError('Remove unreviewed AAAA records before IPv4-only issuance.')


def backup_inventory(folder, project):
    rows = []
    for path in sorted(Path(folder).glob('backup-*.tar.age.json')):
        private_file(path)
        row = json.loads(path.read_text())
        if not BACKUP_NAME.fullmatch(row['name']) or row['name'] + '.json' != path.name or row['project'] != project:
            raise ValueError('Backup identity or filename differs.')
        encrypted = private_file(Path(folder) / row['name'])
        if row['size'] != encrypted.stat().st_size or row['sha256'] != digest(encrypted):
            raise ValueError('Encrypted backup checksum differs; no synchronization or pruning.')
        rows.append(row)
    return sorted(rows, key=lambda r: r['name'])


def prune_backups(folder, project, keep):
    rows = backup_inventory(folder, project)
    if type(keep) is not int or keep <= 0:
        raise ValueError('Positive daily retention is required.')
    daily = {}
    for row in rows:
        daily[row['name'][7:15]] = row
    retained = {r['name'] for r in sorted(daily.values(), key=lambda r: r['name'])[-keep:]}
    for row in rows:
        if row['name'] in retained:
            continue
        (Path(folder) / row['name']).unlink()
        (Path(folder) / (row['name'] + '.json')).unlink()


def decrypt_backup(encrypted, identity, target, log, age='age'):
    private_file(encrypted)
    private_file(identity)
    archive_path = Path(target) / 'backup.tar'
    run([age, '-d', '-i', str(identity), '-o', str(archive_path), str(encrypted)], log, timeout=120)
    os.chmod(archive_path, 0o600)
    # Our writer emits plain tar. Refuse compression wrappers and stop scanning
    # at the bound, instead of allocating an unbounded getmembers() list first.
    with tarfile.open(archive_path, mode='r:') as archive:
        members = []
        has_relay = False
        while True:
            member = archive.next()
            if member is None:
                break
            members.append(member)
            has_relay |= member.name == PRIVATE_LOG_RELAY
            if len(members) > MAX_BACKUP_MEMBERS + has_relay:
                raise ValueError('Backup member count exceeds its bound.')
        names = [m.name for m in members]
        if (len(names) != len(set(names)) or
                sum(m.size for m in members) > MAX_BACKUP_BYTES + 8 * 1024 * 1024 or
                any(not m.isfile() or m.size < 0 or m.name != PurePosixPath(m.name).name for m in members) or
                'archive.json' not in names):
            raise ValueError('Unsafe backup archive refused.')
        if archive.getmember('archive.json').size > 128 * 1024:
            raise ValueError('Backup manifest exceeds its bound.')
        def fields(pairs):
            value = {}
            for key, item in pairs:
                if key in value:
                    raise ValueError('Duplicate backup manifest field.')
                value[key] = item
            return value
        meta = json.load(archive.extractfile('archive.json'), object_pairs_hook=fields,
                         parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Invalid manifest number.')))
        if (not isinstance(meta, dict) or type(meta.get('format')) is not int or
                meta.get('format') not in (1, 2) or type(meta.get('server_major')) is not int or meta.get('server_major') != 17 or
                not re.fullmatch(r'adc_g4_[0-9a-f]{12}', meta.get('project', '')) or
                not re.fullmatch(r'[0-9a-f]{40}', meta.get('source_commit', '')) or
                set(names) != set(meta['files']) | {'archive.json'} or
                'database.dump' not in meta['files']):
            raise ValueError('Backup format or provenance differs.')
        if meta['format'] == 2 and not {'facts.json', 'observations.json'} <= set(names):
            raise ValueError('New backups require snapshot facts and operational history.')
        limits = {'facts.json': 1024 * 1024, 'observations.json': MAX_OBSERVATIONS, PRIVATE_LOG_RELAY: 32 * 1024}
        if any(m.size > limits[m.name] for m in members if m.name in limits):
            raise ValueError('Recovery comparison material exceeds its bound.')
        for member in members:
            destination = Path(target) / member.name
            with destination.open('xb') as stream:
                os.fchmod(stream.fileno(), 0o600)
                shutil.copyfileobj(archive.extractfile(member), stream)
            if member.name != 'archive.json':
                fact = meta['files'][member.name]
                if type(fact['size']) is not int or fact['size'] != destination.stat().st_size or fact['sha256'] != digest(destination):
                    raise ValueError('Decrypted backup checksum differs.')
        if meta['format'] == 2:
            facts = validate_facts(json.loads((Path(target) / 'facts.json').read_text()))
            validate_observations(json.loads((Path(target) / 'observations.json').read_text()))
            validate_target(meta['database_identity'])
            if (meta['database_identity']['project'] != meta['project'] or
                    fingerprint(facts) != meta['facts_sha256'] or meta['snapshot_method'] != 'EXPORTED_REPEATABLE_READ'):
                raise ValueError('Exported snapshot identity differs.')
    return meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default=str(ROOT / '.g4'))
    parser.add_argument('--docker', default='docker')
    parser.add_argument('--context', required=True)
    parser.add_argument('--rehearsal', action='store_true')
    parser.add_argument('--architecture', choices=('amd64', 'arm64'), default='amd64')
    parser.add_argument('--ca-file')
    sub = parser.add_subparsers(dest='action', required=True)
    build_parser = sub.add_parser('build')
    build_parser.add_argument('--artifacts', required=True)
    for name in ('deploy', 'status', 'list-backups', 'operations-status', 'recovery-status'):
        sub.add_parser(name)
    backup = sub.add_parser('backup')
    backup.add_argument('--recipient-file', required=True)
    backup.add_argument('--age', default='age')
    for action in ('upgrade', 'rollback'):
        command = sub.add_parser(action)
        command.add_argument('--recipient-file', required=True)
        command.add_argument('--expected-current-commit', required=True)
        command.add_argument('--age', default='age')
        if action == 'upgrade':
            command.add_argument('--artifacts', required=True)
            command.add_argument('--allow-additive-migrations', action='store_true')
        else:
            command.add_argument('--to-source', required=True)
    restore = sub.add_parser('restore')
    restore.add_argument('--backup-file', required=True)
    restore.add_argument('--identity-file', required=True)
    restore.add_argument('--age', default='age')
    restore.add_argument('--schema-mode', choices=('pg-dump', 'migration-built'), default='pg-dump')
    restore.add_argument('--trusted-synthetic-copy', action='store_true', required=True)
    plain = sub.add_parser('restore-verified-dump')
    plain.add_argument('--dump-file', required=True)
    plain.add_argument('--manifest-file', required=True)
    plain.add_argument('--schema-mode', choices=('pg-dump', 'migration-built'), default='pg-dump')
    plain.add_argument('--trusted-synthetic-copy', action='store_true', required=True)
    tls = sub.add_parser('issue-tls')
    tls.add_argument('--public-ip', required=True)
    tls.add_argument('--certbot', default='certbot')
    renew = sub.add_parser('renew-tls')
    renew.add_argument('--certbot', default='certbot')
    renew.add_argument('--dry-run', action='store_true')
    jobs = sub.add_parser('install-server-jobs')
    jobs.add_argument('--recipient-file', required=True)
    args = parser.parse_args()
    # Server timers keep their original entrypoint. Forward to the retained,
    # hash-verified controller belonging to the latest installed tool release.
    plan_path = Path(args.output) / 'plan.json'
    if args.action != 'build' and plan_path.is_file():
        controller = json.loads(private_file(plan_path).read_text()).get('controller_source_commit')
        if controller:
            if not re.fullmatch('[0-9a-f]{40}', controller):
                raise ValueError('Invalid retained release controller.')
            script = plan_path.parent.parent / 'release_sources' / controller / 'scripts/g4_course.py'
            if script.resolve() != Path(__file__).resolve():
                if not script.is_file():
                    raise ValueError('Retained release controller is missing.')
                os.execv(sys.executable, [sys.executable, str(script)] + sys.argv[1:])
    # Explicit flags win; ambient Compose profiles/files must not activate maintenance.
    for key in tuple(os.environ):
        if key.startswith('COMPOSE_'):
            os.environ.pop(key)
    if args.action == 'build':
        result = build(args.artifacts, args.docker, args.context, args.architecture)
    else:
        course = Course(args.output, args.docker, args.context, rehearsal=args.rehearsal,
                        architecture=args.architecture, ca_file=args.ca_file,
                        resume_additive=getattr(args, 'allow_additive_migrations', False))
        if args.action == 'deploy':
            with exclusive(course.bundle / 'private/release.lock'):
                result = course.deploy()
        elif args.action == 'status':
            result = course.status()
        elif args.action == 'operations-status':
            result = course.operations()
        elif args.action == 'recovery-status':
            result = course.recovery_status()
        elif args.action == 'backup':
            from scripts.g4_release import pending_additive
            with exclusive(course.bundle / 'private/release.lock'):
                if pending_additive(course.bundle):
                    raise ValueError('Resume the additive release before creating a scheduled backup.')
                result = course.backup(args.recipient_file, args.age)
        elif args.action == 'upgrade':
            result = course.upgrade(args.artifacts, args.recipient_file, args.expected_current_commit, args.age,
                                    allow_additive=args.allow_additive_migrations)
        elif args.action == 'rollback':
            result = course.rollback(args.to_source, args.recipient_file, args.expected_current_commit, args.age)
        elif args.action == 'restore':
            result = course.restore(args.backup_file, args.identity_file, args.age, schema_mode=args.schema_mode)
        elif args.action == 'restore-verified-dump':
            result = course.restore_decrypted(args.dump_file, json.loads(private_file(args.manifest_file).read_text()), schema_mode=args.schema_mode)
        elif args.action == 'issue-tls':
            result = course.tls(args.public_ip, args.certbot)
        elif args.action == 'renew-tls':
            result = course.renew(args.certbot, args.dry_run)
        elif args.action == 'install-server-jobs':
            result = course.install_jobs(args.recipient_file)
        else:
            result = {'project': course.plan['project'],
                      'backups': backup_inventory(course.bundle / 'backups', course.plan['project'])}
    print(json.dumps(result, indent=2))
    if args.action in ('operations-status', 'recovery-status') and result.get('code') in (1,2,3):
        raise SystemExit(result['code'])


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError, RuntimeError, subprocess.SubprocessError, tarfile.TarError):
        raise SystemExit('Course operation stopped. Preserve state and inspect private diagnostics; no cloud acceptance granted.') from None

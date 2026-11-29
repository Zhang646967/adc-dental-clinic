"""Offline G4 bundle preparation/inspection: no Docker, SSH, DNS or DB writes.

Creates a NEW private .g4 directory only. It never edits .env/.rc, installs a
certificate, deploys a service, or reports public acceptance from file checks.
"""
import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from config.production_contract import validate_production_inputs

MINI_SECRET_FILE = 'private/wechat-mini-app-secret'
MINI_SECRET_TARGET = '/run/adc-wechat/mini-app-secret'
MINI_SECRET_ENV = 'ADC_WECHAT_MINI_APP_SECRET_FILE'
MINI_ID_ENV = 'ADC_WECHAT_MINI_APP_ID'
PRIVATE_LOG_RELAY = 'private-service-logs.sh'
OBJECT_STORE_TARGET = '/app/private-objects'
COURSE_ROLE_TARGET = '/app/course-role-roster'


def worker_services(plan):
    return ('notification-worker', 'pdf-worker') if plan.get('split_pdf_worker') is True else ('notification-worker',)


def read_mini_secret(path, *, mounted=False):
    info = path.lstat()
    permissions = stat.S_IMODE(info.st_mode)
    permitted = permissions == 0o444 if mounted else not (permissions & 0o077)
    if not stat.S_ISREG(info.st_mode) or not permitted or info.st_size > 4096:
        raise ValueError('Use a regular, private AppSecret file.')
    value = path.read_text(encoding='utf-8').strip()
    if not value or any(ord(c) < 33 or ord(c) > 126 for c in value):
        raise ValueError('AppSecret file must contain one nonempty token.')
    return value



def read_env(path):
    values = {}
    for line in path.read_text(encoding='ascii').splitlines():
        if not line or line.startswith('#'):
            continue
        key, value = line.split('=', 1)
        if key in values:
            raise ValueError('Duplicate private configuration key.')
        values[key] = value
    return values


def pinned_image(value):
    return bool(re.fullmatch(r'(?:sha256:[0-9a-f]{64}|[a-z0-9][a-z0-9._/:\-]*@sha256:[0-9a-f]{64})', value))


def write_private(path, text):
    with path.open('x', encoding='utf-8') as output:
        os.chmod(path, 0o600)
        output.write(text)


def write_env(path, values):
    write_private(path, ''.join(k + '=' + str(v) + '\n' for k, v in values.items()))


def prepare(output, *, host, source_commit, app_image, db_image, nginx_image,
            bind_ip='127.0.0.1', http_port=80, https_port=443, mode='direct_tls',
            access_mode='read-only', architecture='amd64', dataset='rc',
            wechat_mini_app_id=None, wechat_mini_secret_file=None):
    output = Path(output)
    if output.name != '.g4' or output.exists() or output.is_symlink():
        raise ValueError('Use a new private directory named .g4; existing state is never overwritten.')
    if mode not in ('direct_tls', 'mac_tunnel', 'teacher_tunnel'):
        raise ValueError('Unknown deployment mode.')
    if access_mode not in ('read-only', 'course-writable', 'clinic-writable'):
        raise ValueError('Unknown access mode.')
    clinic = access_mode == 'clinic-writable'
    writable = clinic or access_mode == 'course-writable'
    if clinic != (dataset == 'empty') or clinic and mode != 'direct_tls':
        raise ValueError('Clinic installation requires an empty database and direct HTTPS.')
    if dataset not in ('rc', 'course-20', 'empty') or dataset == 'course-20' and not writable:
        raise ValueError('The complete course dataset requires explicit course-writable access.')
    if writable and mode not in ('direct_tls', 'teacher_tunnel'):
        raise ValueError('Course writes require a separate direct HTTPS deployment.')
    if mode == 'teacher_tunnel' and not writable:
        raise ValueError('Teacher trial requires explicit course-writable access.')
    if architecture not in ('amd64', 'arm64') or (writable and architecture == 'arm64' and
            (bind_ip != '127.0.0.1' or http_port == 80 or https_port == 443)):
        raise ValueError('Cloud course images require amd64; arm64 is limited to isolated loopback rehearsals.')
    if mode in ('mac_tunnel','teacher_tunnel') and (bind_ip != '127.0.0.1' or http_port == 18000 or
                                not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*\.trycloudflare\.com', host)):
        raise ValueError('Mac tunnel requires its assigned hostname and a separate IPv4 loopback origin.')
    if not re.fullmatch('[0-9a-f]{40}', source_commit):
        raise ValueError('A complete reviewed source commit is required.')
    if not all(pinned_image(x) for x in (app_image, db_image, nginx_image)):
        raise ValueError('All images must be pinned by SHA-256 digest/image ID.')
    if not db_image.startswith('postgres:17@sha256:') or not nginx_image.startswith('nginx:stable-alpine@sha256:'):
        raise ValueError('This bundle supports pinned PostgreSQL 17 and Nginx stable-alpine only.')
    if ipaddress.ip_address(bind_ip).version != 4:
        raise ValueError('This first bundle uses explicit IPv4 binding; review IPv6 separately.')
    if not all(isinstance(p, int) and 1 <= p <= 65535 for p in (http_port, https_port)) or http_port == https_port:
        raise ValueError('Two distinct valid gateway ports are required.')
    mini_secret = None
    if wechat_mini_app_id is not None or wechat_mini_secret_file is not None:
        if (mode != 'direct_tls' or dataset not in ('empty', 'course-20') or not writable
                or not re.fullmatch(r'wx[0-9a-f]{16}', wechat_mini_app_id or '')
                or wechat_mini_secret_file is None):
            raise ValueError('Provide the mini-program AppID and private AppSecret for direct course HTTPS.')
        mini_secret = read_mini_secret(Path(wechat_mini_secret_file))
    # Validate before creating any files. Secrets are generated separately from
    # the Mac configuration and are never printed.
    project = 'adc_g4_' + secrets.token_hex(6)
    runtime = {
        'DJANGO_SETTINGS_MODULE': 'config.settings.production',
        'ADC_DEPLOYMENT_STAGE': 'production' if writable else 'staging', 'ADC_PUBLIC_HOST': host,
        'DJANGO_SECRET_KEY': secrets.token_urlsafe(64),
        'POSTGRES_DB': 'adc_clinic' if clinic else 'adc_rc_demo', 'POSTGRES_USER': 'adc_g4_runtime',
        'POSTGRES_PASSWORD': secrets.token_urlsafe(48),
        'ADC_DATABASE_OWNER': 'adc_g4_owner', 'DB_HOST': 'db', 'DB_PORT': '5432',
        'ADC_DB_SSLMODE': 'disable', 'ADC_PRIVATE_DB_NETWORK_ACK': '1',
        'ADC_TRUST_PROXY_HEADERS': '1', 'ADC_READ_ONLY': '0' if writable else '1',
        'ADC_OPERATIONS_INSTANCE': project,
        'AI_MODE': 'disabled', 'AI_API_KEY': '', 'OPENAI_API_KEY': '',
    }
    checked = validate_production_inputs(runtime)
    runtime['ADC_PUBLIC_HOST'] = checked.host
    if clinic:
        runtime.update(ADC_CLINIC_INSTALLATION=project, ADC_PATIENT_AUTH_MODE='live',
                       ADC_PATIENT_IDENTITY_PROVIDER='disabled', ADC_SMS_PROVIDER='disabled',
                       ADC_SOURCE_COMMIT=source_commit)
    elif writable:
        runtime['ADC_COURSE_PROJECT'] = project
        runtime['ADC_COURSE_SYNTHETIC'] = '1'
    if dataset == 'course-20':
        runtime.update(ADC_RC_SYNTHETIC='1', ADC_PATIENT_AUTH_MODE='live',
                       ADC_PATIENT_IDENTITY_PROVIDER='disabled', ADC_SOURCE_COMMIT=source_commit,
                       ADC_COURSE_ROLE_FILE=COURSE_ROLE_TARGET + '/roles.json',
                       ADC_PRESCRIPTION_REHEARSAL='1', ADC_DISPENSING_REHEARSAL='1', ADC_STOCK_REHEARSAL='1')
    if mini_secret is not None:
        runtime['ADC_WECHAT_QR_ENABLED'] = '0'
    if mode == 'teacher_tunnel':
        runtime.update(ADC_RC_SYNTHETIC='1',ADC_TEACHER_TEST_MODE='1',ADC_SMS_PROVIDER='demo')
    if mode == 'direct_tls':
        runtime['ADC_OBJECT_STORAGE_ROOT'] = OBJECT_STORE_TARGET
    owner_password = secrets.token_urlsafe(48)
    admin_password = secrets.token_urlsafe(48)
    maintenance = runtime | {
        'DJANGO_SETTINGS_MODULE': 'config.settings.g4_maintenance',
        'ADC_G4_MAINTENANCE': '1', 'ADC_MIGRATION_PASSWORD': owner_password,
        'ADC_READ_ONLY': '0',
    }
    database = {
        'POSTGRES_DB': 'adc_clinic' if clinic else 'adc_rc_demo', 'POSTGRES_USER': 'adc_g4_admin',
        'POSTGRES_PASSWORD': admin_password, 'G4_OWNER_DB_PASSWORD': owner_password,
        'G4_RUNTIME_DB_PASSWORD': runtime['POSTGRES_PASSWORD'],
    }
    output.mkdir(mode=0o700)
    for directory in ('private', 'tls', 'backups'):
        (output / directory).mkdir(mode=0o700)
    # HTTP-01 challenge tokens are intentionally public, unlike certificates'
    # private keys and credentials. Nginx's worker must traverse these folders.
    for directory in ('acme', 'acme/.well-known', 'acme/.well-known/acme-challenge'):
        public_directory = output / directory
        public_directory.mkdir(mode=0o755)
        public_directory.chmod(0o755)
    write_env(output / 'private/runtime.env', runtime)
    write_env(output / 'private/maintenance.env', maintenance)
    write_env(output / 'private/database.env', database)
    write_env(output / 'compose.env', {
        'G4_PROJECT': project, 'G4_SOURCE_COMMIT': source_commit,
        'G4_APP_IMAGE': app_image, 'G4_DB_IMAGE': db_image, 'G4_NGINX_IMAGE': nginx_image,
        'G4_BIND_IP': bind_ip, 'G4_HTTP_PORT': http_port, 'G4_HTTPS_PORT': https_port,
    })
    templates = ROOT / 'deployment/g4'
    tunnel = mode in ('mac_tunnel', 'teacher_tunnel')
    compose_template = 'compose.mac-tunnel.template.yaml' if tunnel else 'compose.template.yaml'
    bundle_files = {compose_template: 'compose.yaml', 'init-db.sh': 'init-db.sh'}
    if not tunnel:
        bundle_files[PRIVATE_LOG_RELAY] = PRIVATE_LOG_RELAY
    for source, target in bundle_files.items():
        (output / target).write_bytes((templates / source).read_bytes())
    if writable:
        compose = (output / 'compose.yaml').read_text()
        if clinic:
            compose = compose.replace('adc_rc_demo', 'adc_clinic')
            compose = compose.replace('    environment: {ADC_RC_SYNTHETIC: "1"}\n', '')
            compose = compose.replace('bootstrap_release_demo', 'initialize_clinic')
            init = output / 'init-db.sh'
            init.write_text(init.read_text().replace('adc_rc_demo', 'adc_clinic'))
        platform = 'linux/' + architecture
        compose = compose.replace('x-app: &app\n', 'x-app: &app\n  platform: ' + platform + '\n')
        for service in ('db', 'gateway'):
            compose = compose.replace('  ' + service + ':\n', '  ' + service + ':\n    platform: ' + platform + '\n')
        compose = compose.replace('    profiles: [writer]\n', '')
        if tunnel:
            compose = compose.replace('restart: "on-failure:5"', 'restart: unless-stopped')
        if dataset == 'course-20':
            compose = compose.replace('command: [python, manage.py, bootstrap_release_demo]',
                                      f'volumes: ["teacher_roles:{COURSE_ROLE_TARGET}"]\n'
                                      '    command: [python, manage.py, bootstrap_course_release]')
            volume = '"monitor_observation:/app/operations/monitor:ro"'
            compose = compose.replace(volume, volume + f', "teacher_roles:{COURSE_ROLE_TARGET}:ro"', 1)
            compose = compose.replace('\nvolumes:\n', '\nvolumes:\n  teacher_roles: {}\n', 1)
            for service, memory in {'db': '768m', 'schema': '768m', 'bootstrap': '1536m',
                                    'web': '1536m', 'notification-worker': '256m', 'pdf-worker': '768m',
                                    'operations': '128m', 'gateway': '128m'}.items():
                compose = compose.replace('  ' + service + ':\n',
                                          '  ' + service + ':\n    mem_limit: ' + memory + '\n')
        if mini_secret is not None:
            secret_path = output / MINI_SECRET_FILE
            write_private(secret_path, mini_secret + '\n')
            # The Docker runtime UID can read the mounted inode. The host
            # directory enclosing it is private and the mount is Web-only.
            secret_path.chmod(0o444)
            compose = compose.replace('  web:\n', '  web:\n'
                '    environment:\n'
                f'      {MINI_ID_ENV}: {wechat_mini_app_id}\n'
                f'      {MINI_SECRET_ENV}: {MINI_SECRET_TARGET}\n', 1)
            compose = compose.replace('"monitor_observation:/app/operations/monitor:ro"',
                f'"monitor_observation:/app/operations/monitor:ro", "./{MINI_SECRET_FILE}:{MINI_SECRET_TARGET}:ro"', 1)
        (output / 'compose.yaml').write_text(compose)
    os.chmod(output / 'init-db.sh', 0o555)
    nginx_template = 'nginx.mac-tunnel.template.conf' if tunnel else 'nginx.template.conf'
    nginx = (templates / nginx_template).read_text().replace('__ADC_HOST__', checked.host)
    (output / 'nginx.conf').write_text(nginx)
    plan = {
        'status': 'PREPARED_NOT_DEPLOYED', 'project': project, 'host': checked.host,
        'operations_schema': 1,
        'split_pdf_worker': not tunnel,
        'object_storage_volume': not tunnel,
        'mode': mode,
        'requested_source_commit': source_commit, 'read_only': not writable,
        'access_mode': access_mode,
        'dataset': dataset,
        'architecture': architecture if writable else None,
        'bind_ip': bind_ip, 'ports': [http_port] if mode in ('mac_tunnel','teacher_tunnel') else [http_port, https_port],
        'images': {'app': app_image, 'db': db_image, 'nginx': nginx_image},
        'public_acceptance_executed': False,
        'pending': ['Actual server/SSH and firewall', 'DNS and trusted TLS',
                    'Image revision/architecture inspection', 'Target backup/restore and monitoring',
                    'Target HTTPS/browser/restart/capacity checks'],
        'file_sha256': {name: hashlib.sha256((output / name).read_bytes()).hexdigest()
                        for name in (*bundle_files.values(), 'nginx.conf')},
    }
    if mini_secret is not None:
        plan['wechat_mini_app_id'] = wechat_mini_app_id
    if tunnel:
        plan['pending'] = ['Live free tunnel and public certificate verification',
                           'Public browser permissions/read-only/CSRF checks',
                           'Private backup/independent restore and service restart checks']
        plan['transport'] = 'Cloudflare edge HTTPS; authenticated outbound tunnel; IPv4 loopback HTTP origin'
        plan['availability'] = 'Temporary: Mac, Docker and tunnel must stay running; hostname changes on tunnel restart'
        if mode == 'teacher_tunnel':
            plan['pending'][1] = 'Public browser permissions, valid writes, account registration and CSRF checks'
            plan['data_scope'] = 'Independent synthetic teacher trial database; never the original RC database'
    write_private(output / 'plan.json', json.dumps(plan, indent=2) + '\n')
    return plan


def inspect_bundle(output, rendered=None, *, resume_source=None):
    output = Path(output)
    plan = json.loads((output / 'plan.json').read_text())
    if not re.fullmatch('adc_g4_[0-9a-f]{12}', plan['project']):
        raise ValueError('Invalid G4 project identity.')
    for name, expected in plan['file_sha256'].items():
        if hashlib.sha256((output / name).read_bytes()).hexdigest() != expected:
            raise ValueError('Prepared public configuration differs; review and regenerate in a new directory.')
    for name in ('compose.env', 'plan.json', 'private/runtime.env', 'private/maintenance.env', 'private/database.env'):
        path = output / name
        if path.is_symlink() or path.stat().st_mode & 0o077:
            raise ValueError('Private configuration must be nonsymlink files with owner-only access.')
    runtime = read_env(output / 'private/runtime.env')
    maintenance = read_env(output / 'private/maintenance.env')
    database = read_env(output / 'private/database.env')
    mini_id = plan.get('wechat_mini_app_id')
    if mini_id is not None:
        private = output / 'private'
        if (not re.fullmatch(r'wx[0-9a-f]{16}', mini_id) or plan.get('mode') != 'direct_tls'
                or plan.get('dataset') not in ('course-20', 'empty') or private.is_symlink()
                or private.stat().st_mode & 0o077):
            raise ValueError('The Web-only secret requires a private direct HTTPS bundle.')
        if any(key in values for key in (MINI_ID_ENV, MINI_SECRET_ENV, 'ADC_WECHAT_MINI_APP_SECRET')
               for values in (runtime, maintenance, database)):
            raise ValueError('Keep the mini-program secret configuration out of shared environments.')
        read_mini_secret(output / MINI_SECRET_FILE, mounted=True)
    if any(values.get('ADC_SOURCE_COMMIT', plan['requested_source_commit']) not in (plan['requested_source_commit'], resume_source)
           for values in (runtime, maintenance)):
        raise ValueError('Runtime and maintenance source identities must match the reviewed application.')
    if runtime.get('ADC_PUBLIC_HOST') != plan['host'] or maintenance.get('ADC_PUBLIC_HOST') != plan['host']:
        raise ValueError('Runtime, maintenance and plan hostname must agree.')
    inputs = validate_production_inputs(runtime)
    access_mode = plan.get('access_mode', 'read-only')
    clinic = access_mode == 'clinic-writable'
    writable = clinic or access_mode == 'course-writable'
    if (access_mode not in ('read-only', 'course-writable', 'clinic-writable') or
            plan['read_only'] != (not writable) or inputs.read_only != (not writable) or
            runtime['DJANGO_SETTINGS_MODULE'] != 'config.settings.production' or
            (access_mode == 'course-writable' and (plan.get('mode') not in ('direct_tls','teacher_tunnel') or
                           runtime.get('ADC_DEPLOYMENT_STAGE') != 'production' or
                           runtime.get('ADC_COURSE_PROJECT') != plan['project'] or
                           runtime.get('ADC_COURSE_SYNTHETIC') != '1'))):
        raise ValueError('Reviewed access mode, deployment mode and runtime must agree.')
    if clinic != (plan.get('dataset') == 'empty'):
        raise ValueError('Clinic access requires the production installation profile.')
    if clinic:
        if (plan.get('mode') != 'direct_tls' or any(e.get('POSTGRES_DB') != 'adc_clinic'
                for e in (runtime, maintenance, database)) or any(
                    e.get('ADC_DEPLOYMENT_STAGE') != 'production'
                    or e.get('ADC_CLINIC_INSTALLATION') != plan['project']
                    or e.get('ADC_OPERATIONS_INSTANCE') != plan['project']
                    or e.get('ADC_PATIENT_AUTH_MODE') != 'live'
                    or any(k in e for k in ('ADC_COURSE_PROJECT', 'ADC_COURSE_SYNTHETIC',
                             'ADC_RC_SYNTHETIC', 'ADC_CLINICAL_SYNTHETIC', 'ADC_TEACHER_TEST_MODE',
                             'ADC_COURSE_ROLE_FILE', 'ADC_PUBLIC_TRIAL_ROLE_FILE'))
                    for e in (runtime, maintenance))):
            raise ValueError('Clinic installation contains foreign installation or training configuration.')
    if plan.get('mode') == 'teacher_tunnel' and (not writable or runtime.get('ADC_RC_SYNTHETIC')!='1' or runtime.get('ADC_TEACHER_TEST_MODE')!='1'):
        raise ValueError('Teacher writes are limited to the separate synthetic trial.')
    if runtime['AI_MODE'] != 'disabled' or runtime.get('ADC_MIGRATION_PASSWORD') or runtime.get('ADC_G4_MAINTENANCE'):
        raise ValueError('Runtime must not receive maintenance credentials/flags or external AI.')
    if (plan.get('split_pdf_worker') is True and plan.get('mode') != 'direct_tls') or 'ADC_WORKER_ROLE' in runtime:
        raise ValueError('Worker roles must be scoped to the reviewed direct services.')
    object_volume = plan.get('object_storage_volume') is True
    if object_volume and (plan.get('mode') != 'direct_tls' or
            any(values.get('ADC_OBJECT_STORAGE_ROOT') != OBJECT_STORE_TARGET for values in (runtime, maintenance))):
        raise ValueError('The shared object directory must use the private runtime mount.')
    if plan.get('dataset') == 'course-20' and (not writable or runtime.get('ADC_RC_SYNTHETIC') != '1'
            or runtime.get('ADC_PATIENT_AUTH_MODE') != 'live'):
        raise ValueError('Course business data and live authentication must remain separately identified.')
    if (maintenance.get('DJANGO_SETTINGS_MODULE') != 'config.settings.g4_maintenance' or
            maintenance.get('ADC_G4_MAINTENANCE') != '1' or
            maintenance.get('ADC_MIGRATION_PASSWORD') != database['G4_OWNER_DB_PASSWORD'] or
            runtime['POSTGRES_PASSWORD'] != database['G4_RUNTIME_DB_PASSWORD'] or
            runtime['DJANGO_SECRET_KEY'] != maintenance['DJANGO_SECRET_KEY']):
        raise ValueError('Owner/runtime private configuration is inconsistent.')
    passwords = [database['POSTGRES_PASSWORD'], database['G4_OWNER_DB_PASSWORD'], database['G4_RUNTIME_DB_PASSWORD']]
    if len(set(passwords)) != 3 or any(len(p) < 32 for p in passwords):
        raise ValueError('Admin, migration and runtime passwords must be separate strong values.')
    roster_enabled = 'ADC_COURSE_ROLE_FILE' in runtime or 'ADC_COURSE_ROLE_FILE' in maintenance
    if roster_enabled and (plan.get('dataset') != 'course-20' or any(
            values.get('ADC_COURSE_ROLE_FILE') != COURSE_ROLE_TARGET + '/roles.json'
            for values in (runtime, maintenance))):
        raise ValueError('The course role roster must use its local private mount.')
    if rendered:
        doc = json.loads(Path(rendered).read_text())
        services = doc['services']
        workers = worker_services(plan)
        expected_services = {'db', 'schema', 'bootstrap', 'web', 'gateway', *workers}
        if plan.get('operations_schema') == 1:
            expected_services.add('operations')
        if set(services) != expected_services:
            raise ValueError('Unexpected deployment services.')
        if not doc['networks']['private'].get('internal') or any(n.get('external') for n in doc['networks'].values()):
            raise ValueError('G4 database network must remain private and self-contained.')
        for name, service in services.items():
            if service.get('privileged') or service.get('network_mode') or service.get('container_name'):
                raise ValueError('Unsafe deployment service option.')
            if name != 'gateway' and service.get('ports'):
                raise ValueError('Only the HTTPS gateway may publish ports.')
        if roster_enabled:
            volume = doc.get('volumes', {}).get('teacher_roles', {})
            if volume.get('name') != plan['project'] + '_teacher_roles' or volume.get('external'):
                raise ValueError('Use the course role volume owned by this deployment.')
        for name, service in services.items():
            mounts = [mount for mount in service.get('volumes', []) if mount.get('source') == 'teacher_roles'
                      or mount.get('target') == COURSE_ROLE_TARGET]
            if roster_enabled and name in {'bootstrap', 'web'}:
                expected = {'type': 'volume', 'source': 'teacher_roles', 'target': COURSE_ROLE_TARGET}
                if (len(mounts) != 1 or any(mounts[0].get(key) != value for key, value in expected.items())
                        or bool(mounts[0].get('read_only')) != (name == 'web')):
                    raise ValueError('Course credentials require bootstrap-write and Web-read-only mounts.')
            elif mounts:
                raise ValueError('Only course bootstrap and Web may mount the course credentials.')
        if object_volume:
            volume = doc.get('volumes', {}).get('private_objects', {})
            if volume.get('name') != plan['project'] + '_private_objects' or volume.get('external'):
                raise ValueError('Use the object volume owned by this deployment.')
            for name, service in services.items():
                mounts = [mount for mount in service.get('volumes', []) if mount.get('target') == OBJECT_STORE_TARGET
                          or mount.get('source') == 'private_objects']
                expected = {'type': 'volume', 'source': 'private_objects', 'target': OBJECT_STORE_TARGET}
                if name in {'schema', 'web', 'pdf-worker'}:
                    if len(mounts) != 1 or any(mounts[0].get(key) != value for key, value in expected.items()) or mounts[0].get('read_only'):
                        raise ValueError('Private object storage requires the reviewed writer and recovery mounts.')
                elif mounts:
                    raise ValueError('The private object volume is limited to writers and recovery.')
        apps = ('web', *workers, *(['operations'] if plan.get('operations_schema') == 1 else []))
        for name in apps:
            expected_env = runtime
            if name == 'web' and mini_id is not None:
                expected_env = runtime | {MINI_ID_ENV: mini_id, MINI_SECRET_ENV: MINI_SECRET_TARGET}
            if len(workers) == 2 and name in workers:
                expected_env = runtime | {'ADC_WORKER_ROLE': 'pdf' if name == 'pdf-worker' else 'notifications'}
            if services[name]['environment'] != expected_env or services[name]['image'] != plan['images']['app']:
                raise ValueError('Runtime service configuration does not match the reviewed bundle.')
        if mini_id is not None:
            secret_path = (output / MINI_SECRET_FILE).resolve()
            for name, service in services.items():
                mounts = [mount for mount in service.get('volumes', [])
                          if mount.get('target') == MINI_SECRET_TARGET
                          or (mount.get('type') == 'bind' and Path(mount['source']).resolve() == secret_path)]
                if name != 'web':
                    if mounts:
                        raise ValueError('Only Web may receive the mini-program secret.')
                    continue
                if len(mounts) != 1 or not (
                        mounts[0].get('type') == 'bind' and mounts[0].get('read_only') is True
                        and mounts[0].get('target') == MINI_SECRET_TARGET
                        and Path(mounts[0]['source']).resolve() == secret_path):
                    raise ValueError('The Web secret requires its exact read-only file mount.')
        if clinic and (services['bootstrap']['command'] != ['python', 'manage.py', 'initialize_clinic']
                       or services['bootstrap']['environment'] != maintenance):
            raise ValueError('Clinic initialization must use its reviewed maintenance environment.')
        expected_restart = 'on-failure' if PRIVATE_LOG_RELAY in plan['file_sha256'] else 'unless-stopped'
        for name in workers:
            worker = services[name]
            if writable and (worker.get('profiles') or worker.get('restart') != expected_restart):
                raise ValueError('The writer must start with the bundle and match its reviewed restart policy.')
        if writable and any(service.get('platform') != 'linux/' + plan['architecture'] for service in services.values()):
            raise ValueError('All course services must use the reviewed image architecture.')
        ports = services['gateway'].get('ports', [])
        tunnel = plan.get('mode') in ('mac_tunnel', 'teacher_tunnel')
        targets = (80,) if tunnel else (80, 443)
        actual = {int(p['target']): int(p.get('published', 0)) for p in ports}
        if len(ports) != len(targets) or actual != dict(zip(targets, plan['ports'], strict=True)):
            raise ValueError('Gateway ports do not match the reviewed host ports.')
        if any(p.get('host_ip') != plan['bind_ip'] for p in ports):
            raise ValueError('Gateway binding does not match the reviewed plan.')
        if tunnel and plan['bind_ip'] != '127.0.0.1':
            raise ValueError('Mac tunnel origin must use the reviewed IPv4 loopback port.')
    return {'status': 'PREPARED_NOT_DEPLOYED', 'configuration_checks': 'PASS',
            'project': plan['project'], 'host': inputs.host, 'read_only': inputs.read_only,
            'access_mode': access_mode,
            'tls_files_present': all((output / 'tls' / p).is_file() for p in ('fullchain.pem', 'privkey.pem')),
            'public_acceptance_executed': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    prepare_parser = sub.add_parser('prepare')
    for name in ('host', 'source-commit', 'app-image', 'db-image', 'nginx-image'):
        prepare_parser.add_argument('--' + name, required=True)
    prepare_parser.add_argument('--output', default=str(ROOT / '.g4'))
    prepare_parser.add_argument('--bind-ip', default='127.0.0.1')
    prepare_parser.add_argument('--http-port', type=int, default=80)
    prepare_parser.add_argument('--https-port', type=int, default=443)
    prepare_parser.add_argument('--mode', choices=('direct_tls', 'mac_tunnel', 'teacher_tunnel'), default='direct_tls')
    prepare_parser.add_argument('--access-mode', choices=('read-only', 'course-writable', 'clinic-writable'), default='read-only')
    prepare_parser.add_argument('--architecture', choices=('amd64', 'arm64'), default='amd64')
    prepare_parser.add_argument('--dataset', choices=('rc', 'course-20', 'empty'), default='rc')
    prepare_parser.add_argument('--wechat-mini-app-id')
    prepare_parser.add_argument('--wechat-mini-secret-file', type=Path)
    inspect_parser = sub.add_parser('inspect')
    inspect_parser.add_argument('--output', default=str(ROOT / '.g4'))
    inspect_parser.add_argument('--rendered-compose')
    args = parser.parse_args()
    try:
        if args.action == 'prepare':
            plan = prepare(args.output, host=args.host, source_commit=args.source_commit,
                           app_image=args.app_image, db_image=args.db_image, nginx_image=args.nginx_image,
                           bind_ip=args.bind_ip, http_port=args.http_port, https_port=args.https_port,
                           mode=args.mode, access_mode=args.access_mode, architecture=args.architecture,
                           dataset=args.dataset, wechat_mini_app_id=args.wechat_mini_app_id,
                           wechat_mini_secret_file=args.wechat_mini_secret_file)
            result = {'status': plan['status'], 'project': plan['project'], 'host': plan['host'],
                      'credentials': 'private files only; not displayed', 'public_acceptance_executed': False}
        else:
            result = inspect_bundle(args.output, args.rendered_compose)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, KeyError):
        raise SystemExit('G4 preparation/inspection stopped. Preserve partial state; inspect private files locally. No deployment performed.') from None

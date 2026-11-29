"""Prepare encrypted WAL archiving and verify restored data in a new, isolated cluster."""
import argparse
from configparser import ConfigParser, Error as ConfigError
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adc_core.operations_store import PrivateStore
from scripts.recovery_facts import MAX_FACTS, collect, compare, validate

TEMPLATE = ROOT / 'deployment/g4/pgbackrest.template.conf'
RPO_TARGET_SECONDS = 300
STANZA = 'adc'
# Restrict identifiers used in pgBackRest's INI and PostgreSQL's generated
# shell commands. Placeholder %f/%p are invoked only by PostgreSQL itself.
SAFE_PATH = re.compile(r'/[a-zA-Z0-9._/-]{1,511}')
DB_IDENTIFIER = re.compile(r'[a-zA-Z_][a-zA-Z0-9_]{0,62}')
PASSPHRASE = re.compile(r'[a-zA-Z0-9/+_.=-]{32,128}')
BACKUP_SET = re.compile(r'[0-9]{8}-[0-9]{6}F(?:_[0-9]{8}-[0-9]{6}[DI])?')
RECOVERY_PORT = 5432


def safe_path(value):
    path = Path(value)
    if not path.is_absolute() or '..' in path.parts or not SAFE_PATH.fullmatch(str(path)):
        raise ValueError('Use an explicit filesystem path supported by the recovery profile.')
    if path.is_symlink():
        raise ValueError('Recovery paths cannot be symbolic links.')
    path = path.resolve()
    if not SAFE_PATH.fullmatch(str(path)):
        raise ValueError('The canonical recovery path is unsupported.')
    return path


def private_directory(value):
    path = safe_path(value)
    info = path.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise ValueError('Recovery directories must be owner-only.')
    return path


def read_private(value, limit):
    path = safe_path(value)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        PrivateStore.check_file(info)
        if info.st_size > limit:
            raise ValueError('Recovery input exceeds its size bound.')
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError('Recovery input exceeds its size bound.')
    return path, data.decode('utf-8')


def write_private(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def disjoint(*paths):
    for i, current in enumerate(paths):
        if any(current == other or current in other.parents or other in current.parents for other in paths[:i]):
            raise ValueError('Primary data, repository and recovery output must use separate paths.')


def new_directory(value):
    path = safe_path(value)
    private_directory(path.parent)
    if path.exists():
        raise ValueError('Recovery requires a new isolated directory.')
    return path


def rendered(primary_dir, repository, passphrase):
    return (TEMPLATE.read_text(encoding='utf-8')
            .replace('__PRIMARY_DATA__', str(primary_dir))
            .replace('__REPOSITORY__', str(repository))
            .replace('__PASSPHRASE__', passphrase))


def pgbackrest_command(executable, config):
    return [str(safe_path(executable)), f'--config={config}', f'--stanza={STANZA}',
            f'--config-include-path={config.parent / "include"}',
            '--log-level-console=off', '--log-level-stderr=off', '--log-level-file=off']


def archive_config(command):
    archive_push = shlex.join(['/usr/bin/env', '-i', *command, 'archive-push']) + ' "%p"'
    return ("archive_mode=on\narchive_timeout=300\nwal_level=replica\n"
            f"archive_command='{archive_push}'\n")


def prepare(*, primary_dir, repository, cipher_file, target_dir, pgbackrest):
    primary_dir, repository = private_directory(primary_dir), private_directory(repository)
    cipher_path, cipher = read_private(cipher_file, 256)
    cipher = cipher.strip()
    if not PASSPHRASE.fullmatch(cipher):
        raise ValueError('Supply a strong repository passphrase in a private file.')
    target = new_directory(target_dir)
    disjoint(primary_dir, repository, target, cipher_path)
    command = pgbackrest_command(pgbackrest, target / 'pgbackrest.conf')
    target.mkdir(mode=0o700)
    (target / 'include').mkdir(mode=0o700)
    write_private(target / 'pgbackrest.conf', rendered(primary_dir, repository, cipher))
    write_private(target / 'postgresql-archive.conf', archive_config(command))
    return {'status': 'WAL_PROFILE_PREPARED', 'archive_timeout_seconds': RPO_TARGET_SECONDS,
            'repository_encrypted': True, 'retained_full_backups': 7,
            'activation': 'REVIEWED_POSTGRESQL_INCLUDE_AND_PGBACKREST_STANZA_REQUIRED'}


def config_from_file(value):
    path, source = read_private(value, 8192)
    config = ConfigParser(interpolation=None)
    try:
        config.read_string(source)
        # The reviewed primary path identifies what must stay untouched. The
        # disk itself may have been lost before a disaster recovery.
        primary_dir = safe_path(config[STANZA]['pg1-path'])
        repository = private_directory(config['global']['repo1-path'])
        cipher = config['global']['repo1-cipher-pass']
    except (ConfigError, KeyError):
        raise ValueError('WAL profile format differs.') from None
    if not PASSPHRASE.fullmatch(cipher) or source != rendered(primary_dir, repository, cipher):
        raise ValueError('WAL profile differs from the reviewed encrypted configuration.')
    if any(private_directory(path.parent / 'include').iterdir()):
        raise ValueError('Unexpected pgBackRest include configuration.')
    disjoint(primary_dir, repository, path)
    return path, primary_dir, repository


def validate_archive(config, pgbackrest):
    command = pgbackrest_command(pgbackrest, config)
    _, source = read_private(config.parent / 'postgresql-archive.conf', 4096)
    if source != archive_config(command):
        raise ValueError('PostgreSQL WAL include differs from the reviewed profile.')
    return command


def target_time(value):
    if not isinstance(value, str) or len(value) > 40:
        raise ValueError('Provide an explicit recovery timestamp with timezone.')
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except (OverflowError, ValueError):
        raise ValueError('Provide an explicit recovery timestamp with timezone.') from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError('Provide an explicit recovery timestamp with timezone.')
    target = parsed.astimezone(timezone.utc)
    if target > datetime.now(timezone.utc):
        raise ValueError('The recovery point must already have occurred.')
    return target.isoformat(sep=' ')


def recovery_plan(*, config, target_dir, point, facts, pgbackrest, timeline, backup_set=None):
    config, primary, repository = config_from_file(config)
    destination = new_directory(target_dir)
    if len(os.fsencode(destination / 'sock' / f'.s.PGSQL.{RECOVERY_PORT}')) > 100:
        raise ValueError('The private Unix socket path is too long.')
    facts_path, source = read_private(facts, MAX_FACTS + 1024)
    disjoint(primary, repository, destination, facts_path)
    reviewed = json.loads(source)
    if isinstance(reviewed, dict) and set(reviewed) == {'snapshot', 'facts'} and reviewed['snapshot'] is None:
        reviewed = reviewed['facts']
    expected = validate(reviewed)
    if expected['v'] != 2:
        raise ValueError('PITR comparison requires both database and private-object facts.')
    point = target_time(point)
    if timeline != 'latest' and not re.fullmatch(r'[1-9][0-9]{0,9}', timeline):
        raise ValueError('Invalid recovery timeline.')
    if backup_set is not None and not BACKUP_SET.fullmatch(backup_set):
        raise ValueError('Invalid reviewed backup set.')
    command = validate_archive(config, pgbackrest) + [
        'restore', f'--pg1-path={destination / "data"}', '--type=time', f'--target={point}',
        f'--target-timeline={timeline}', '--target-action=pause', '--no-delta', '--no-link-all',
        f'--tablespace-map-all={destination / "tablespaces"}',
    ]
    if backup_set is not None:
        command.append(f'--set={backup_set}')
    return destination, expected, command, point


def _run(command, timeout):
    # pgBackRest environment options override its reviewed configuration file.
    environment = {key: value for key, value in os.environ.items() if not key.startswith('PGBACKREST_')}
    result = subprocess.run(command, check=False, timeout=timeout, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=environment)
    if result.returncode:
        raise ValueError('Isolated restore tool failed.')


def _isolated_files(destination, command, point, timeline):
    postgres_data = private_directory(destination / 'data')
    if (postgres_data / 'PG_VERSION').read_text(encoding='ascii').strip() != '17':
        raise ValueError('The restored cluster must use PostgreSQL 17.')
    socket = destination / 'sock'
    socket.mkdir(mode=0o700)
    write_private(destination / 'pg_hba.conf', 'local all all trust\n')
    write_private(destination / 'pg_ident.conf', '')
    # Never use a recovered primary config or inherited postgresql.auto.conf.
    # Supply only the reviewed archive-get command and pause settings.
    archive_get = shlex.join(['/usr/bin/env', '-i', *command[:command.index('restore')]] +
                             [f'--pg1-path={postgres_data}', 'archive-get']) + ' "%f" "%p"'
    replacement = postgres_data / 'adc-isolated-auto.conf'
    write_private(replacement, '')
    os.replace(replacement, postgres_data / 'postgresql.auto.conf')
    if not (postgres_data / 'recovery.signal').is_file():
        raise ValueError('Restored data did not enter recovery mode.')
    conf = destination / 'postgresql.conf'
    write_private(conf,
                  "listen_addresses=''\narchive_mode=off\nhot_standby=on\n"
                  "unix_socket_permissions=0700\nlog_min_messages=panic\n"
                  "log_min_error_statement=panic\nlog_error_verbosity=terse\nlog_statement=none\n"
                  "log_parameter_max_length=0\nlog_parameter_max_length_on_error=0\n"
                  "log_min_duration_statement=-1\nlog_duration=off\nlogging_collector=off\n"
                  f"port={RECOVERY_PORT}\n"
                  f"unix_socket_directories='{socket}'\nhba_file='{destination / 'pg_hba.conf'}'\n"
                  f"ident_file='{destination / 'pg_ident.conf'}'\n"
                  f"restore_command='{archive_get}'\nrecovery_target_time='{point}'\n"
                  f"recovery_target_timeline='{timeline}'\nrecovery_target_action='pause'\n")
    return postgres_data, socket, conf


def compare_paused(socket, database, user, expected, wait):
    import psycopg
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        try:
            connection = psycopg.connect(host=str(socket), port=RECOVERY_PORT,
                                         dbname=database, user=user, connect_timeout=2)
        except psycopg.OperationalError:
            time.sleep(0.25)
            continue
        with connection:
            connection.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            recovery, status = connection.execute(
                'SELECT pg_is_in_recovery(),pg_get_wal_replay_pause_state()').fetchone()
            if not recovery:
                raise ValueError('The isolated database did not remain in PostgreSQL recovery.')
            if status == 'paused':
                return compare(expected, collect(connection))
        time.sleep(0.25)
    raise ValueError('WAL replay did not pause at the reviewed recovery point.')


def restore(*, config, target_dir, point, facts, pgbackrest, timeline, backup_set, pg_ctl, database, user, wait):
    if os.geteuid() == 0 or not DB_IDENTIFIER.fullmatch(database) or not DB_IDENTIFIER.fullmatch(user):
        raise ValueError('Use an identified non-root database owner and database.')
    destination, expected, command, point = recovery_plan(
        config=config, target_dir=target_dir, point=point, facts=facts, pgbackrest=pgbackrest,
        timeline=timeline, backup_set=backup_set)
    pg_ctl = str(safe_path(pg_ctl))
    destination.mkdir(mode=0o700)
    (destination / 'data').mkdir(mode=0o700)
    (destination / 'tablespaces').mkdir(mode=0o700)
    _run(command, timeout=1800)
    data, socket, conf = _isolated_files(destination, command, point, timeline)
    log = destination / 'postgres.log'
    write_private(log, '')
    try:
        _run([pg_ctl, '-D', str(data), '-l', str(log), '-o', f'-c config_file={conf}', '-W', 'start'],
             timeout=30)
        result = compare_paused(socket, database, user, expected, wait)
    finally:
        if (data / 'postmaster.pid').is_file():
            _run([pg_ctl, '-D', str(data), '-w', '-t', '30', '-m', 'fast', 'stop'], timeout=35)
    return {'status': 'ISOLATED_PITR_VERIFIED_AND_STOPPED', 'target_time': point, 'comparison': result}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    render_parser = actions.add_parser('prepare')
    for option in ('primary-dir', 'repository', 'cipher-file', 'target-dir'):
        render_parser.add_argument('--' + option, required=True)
    render_parser.add_argument('--pgbackrest', default='/usr/bin/pgbackrest')
    check_parser = actions.add_parser('validate')
    check_parser.add_argument('--config', required=True)
    check_parser.add_argument('--pgbackrest', default='/usr/bin/pgbackrest')
    for action in ('plan', 'restore'):
        subparser = actions.add_parser(action)
        subparser.add_argument('--config', required=True)
        subparser.add_argument('--target-dir', required=True)
        subparser.add_argument('--target-time', dest='point', required=True)
        subparser.add_argument('--facts', required=True)
        subparser.add_argument('--pgbackrest', default='/usr/bin/pgbackrest')
        subparser.add_argument('--timeline', default='latest')
        subparser.add_argument('--backup-set')
        if action == 'restore':
            subparser.add_argument('--pg-ctl', required=True)
            subparser.add_argument('--database', required=True)
            subparser.add_argument('--user', required=True)
            subparser.add_argument('--wait', type=int, choices=range(5, 301), default=120)
    options = vars(parser.parse_args(argv))
    action = options.pop('action')
    try:
        if action == 'prepare':
            result = prepare(**options)
        elif action == 'validate':
            config, _, _ = config_from_file(options['config'])
            validate_archive(config, options['pgbackrest'])
            result = {'status': 'WAL_PROFILE_VALID', 'archive_timeout_seconds': RPO_TARGET_SECONDS}
        elif action == 'plan':
            _, _, _, point = recovery_plan(**options)
            result = {'status': 'ISOLATED_PITR_PLANNED', 'target_time': point,
                      'steps': ['restore_into_new_directory', 'replay_while_private', 'pause_at_time',
                                'compare_database_and_objects', 'stop_isolated_database']}
        else:
            result = restore(**options)
    except Exception:
        # Third-party restore and database diagnostics may include filesystem
        # paths, repository metadata or SQL. Never send raw exceptions to stdout.
        print('PITR validation or execution failed.', file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

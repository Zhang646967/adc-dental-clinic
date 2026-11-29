"""Versioned, bounded PostgreSQL facts; no Django setup or business writes.

The host sends this exact reader into the identified maintenance image. With
--hold, its exported read-only snapshot stays open until pg_dump has finished.
Binary columns are reduced to length and SHA-256 inside PostgreSQL. Objects
referenced by that same snapshot are read back through the private storage API.
"""
import hashlib
import json
import os
import re
import sys

LEGACY_METHOD = 'PG17_JSONB_SHA256_V1'
METHOD = 'PG17_BINARY_OBJECT_SHA256_V2'
MAX_FACTS = 1024 * 1024
MAX_TABLES = 512
MAX_ROWS = 1_000_000
MAX_OBJECT_REFERENCES = 1_000_000
HEX = re.compile(r'[0-9a-f]{64}')
OBJECT_COLUMNS = {'storage_key', 'storage_sha256', 'storage_size'}
# These tables cannot establish a recovered business fact. Their schemas still
# participate in comparison; expiring provider tokens and worker ownership do not.
VOLATILE_TABLES = ('public.adc_shared_cache', 'public.adc_cache_refresh_lease', 'public.adc_pdf_job_lease')
OBJECT_FIELDS = {
    'adc_web_login_ticket': ('web-login-qr', None),
    'adc_profile_media': ('profile-image', 'digest'),
    'adc_insurance_catalogue': ('insurance-source', 'source_digest'),
    'adc_statement_batch': ('statement-source', 'digest'),
    'adc_archive_package': ('archive-pdf', 'pdf_sha256'),
    'adc_record_copy_file': ('record-copy-pdf', 'sha256'),
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False).encode('ascii')


def fingerprint(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def validate(value):
    if not isinstance(value, dict) or type(value.get('v')) is not int or value['v'] not in (1, 2):
        raise ValueError('Database facts format differs.')
    legacy = value['v'] == 1
    keys = {'v', 'method', 'tables'} if legacy else {'v', 'method', 'tables', 'object_manifest'}
    if (set(value) != keys or value['method'] != (LEGACY_METHOD if legacy else METHOD) or
            not isinstance(value['tables'], dict) or
            not 1 <= len(value['tables']) <= (256 if legacy else MAX_TABLES) or
            len(canonical(value)) > MAX_FACTS):
        raise ValueError('Database facts format differs.')
    for name, fact in value['tables'].items():
        if not legacy and name in VOLATILE_TABLES:
            if (not isinstance(fact, dict) or set(fact) != {'schema_sha256'} or
                    not isinstance(fact['schema_sha256'], str) or not HEX.fullmatch(fact['schema_sha256'])):
                raise ValueError('Recovery infrastructure schema facts differ.')
            continue
        if (not re.fullmatch(r'public\.[a-zA-Z_][a-zA-Z0-9_]{0,62}', name) or
                not isinstance(fact, dict) or set(fact) != {'rows', 'sha256', 'schema_sha256'} or
                type(fact['rows']) is not int or not 0 <= fact['rows'] <= MAX_ROWS or
                any(not isinstance(fact[key], str) or not HEX.fullmatch(fact[key])
                    for key in ('sha256', 'schema_sha256'))):
            raise ValueError('Database table facts differ.')
    if not legacy:
        validate_objects(value['object_manifest'])
    return value


def validate_objects(manifest):
    if (not isinstance(manifest, dict) or set(manifest) != {'references', 'sha256'} or
            type(manifest['references']) is not int or not 0 <= manifest['references'] <= MAX_OBJECT_REFERENCES or
            not isinstance(manifest['sha256'], str) or not HEX.fullmatch(manifest['sha256'])):
        raise ValueError('Private object facts format differs.')


def compare(expected, actual):
    validate(expected)
    validate(actual)
    if expected != actual:
        # Never disclose table contents, clinical data or financial references.
        raise ValueError('Restored database facts differ; runtime remains stopped.')
    result = {'method': expected['method'], 'tables': len(expected['tables']),
              'rows': sum(f.get('rows', 0) for f in expected['tables'].values()),
              'facts_sha256': fingerprint(expected)}
    if expected['v'] == 2:
        result['object_manifest'] = expected['object_manifest']
    return result


def _projection(sql, relation, columns):
    binary = {name for name, kind, *_ in columns if kind == 'bytea'}
    if not binary:
        return sql.SQL('SELECT t.* FROM {} t').format(relation)
    # Build the row with bytea projected away first. Using to_jsonb(t) followed
    # by a replacement would still allocate the original large hexadecimal value.
    projected = []
    for name, *_ in columns:
        column = sql.Identifier('t', name)
        if name in binary:
            column = sql.SQL('''CASE WHEN {column} IS NULL THEN NULL
                ELSE jsonb_build_array(octet_length({column}),encode(sha256({column}),'hex'))
                END AS {name}''').format(column=column, name=sql.Identifier(name))
        projected.append(column)
    return sql.SQL('SELECT {} FROM {} t').format(sql.SQL(',').join(projected), relation)


def _objects(connection, sql, namespace, table, columns, legacy, manifest, read_object, remaining):
    names = {name for name, *_ in columns}
    if not names.intersection(OBJECT_COLUMNS):
        return 0
    if table not in OBJECT_FIELDS or not OBJECT_COLUMNS <= names:
        raise ValueError('Unsupported private object reference schema.')
    relation = sql.Identifier(namespace, table)
    supplied = sql.SQL("storage_key IS DISTINCT FROM '' OR storage_sha256 IS DISTINCT FROM '' OR storage_size IS NOT NULL")
    if legacy:
        # A legacy checksum cannot certify an external object. Even trusted
        # callers must never use it to opt a live referenced object out.
        if connection.execute(sql.SQL('SELECT EXISTS(SELECT 1 FROM {} WHERE {})')
                              .format(relation, supplied)).fetchone()[0]:
            raise ValueError('Legacy recovery facts cannot certify private objects.')
        return 0
    object_namespace, summary = OBJECT_FIELDS[table]
    query = sql.SQL('''SELECT storage_key,storage_sha256,storage_size,{}
        FROM {} WHERE {}
        ORDER BY storage_key COLLATE "C",storage_sha256 COLLATE "C",storage_size''').format(
        sql.Identifier(summary) if summary else sql.Identifier('storage_sha256'), relation, supplied)
    count = 0
    with connection.cursor(name='recovery_objects') as cursor:
        cursor.execute(query)
        for key, digest, size, recorded_digest in cursor:
            if (not isinstance(digest, str) or not HEX.fullmatch(digest) or key != f'{object_namespace}/{digest}' or
                    digest != recorded_digest or type(size) is not int or size < 1):
                raise ValueError('Private object reference is inconsistent.')
            count += 1
            if count > remaining:
                raise ValueError('Private object references exceed the recovery bound.')
            body = _read_object(read_object, key, digest)
            if len(body) != size or hashlib.sha256(body).hexdigest() != digest:
                raise ValueError('Private object contents differ from the database reference.')
            manifest.update(canonical([namespace, table, key, digest, size]) + b'\n')
    return count


def _read_object(read_object, key, digest):
    if read_object is None:
        from adc_core.storage import StorageError, get_bytes
        from django.core.exceptions import ImproperlyConfigured
        try:
            return get_bytes(key, digest)
        except (StorageError, ImproperlyConfigured, OSError, ValueError):
            raise ValueError('Private object is missing or cannot be validated.') from None
    return read_object(key, digest)


def collect(connection, *, legacy=False, read_object=None):
    """Called within ONE read-only repeatable-read transaction."""
    from psycopg import sql
    connection.execute("SET LOCAL timezone='UTC'")
    connection.execute("SET LOCAL datestyle='ISO, YMD'")
    connection.execute("SET LOCAL intervalstyle='postgres'")
    connection.execute("SET LOCAL statement_timeout='120s'")
    connection.execute("SET LOCAL lock_timeout='5s'")
    if connection.info.server_version // 10000 != 17:
        raise ValueError('PostgreSQL 17 is required.')
    relations = connection.execute("""SELECT n.nspname,c.relname,c.relkind FROM pg_class c
        JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname NOT IN ('pg_catalog','information_schema')
        AND n.nspname NOT LIKE 'pg_toast%' AND c.relkind IN ('r','p','m','f')
        ORDER BY 1,2""").fetchall()
    if (not 1 <= len(relations) <= (256 if legacy else MAX_TABLES) or
            any(n != 'public' or k != 'r' for n, _, k in relations)):
        raise ValueError('Unsupported database relation scope; no partial comparison.')
    # Protect definitions from concurrent DDL while allowing normal writes.
    connection.execute(sql.SQL('LOCK TABLE {} IN ACCESS SHARE MODE').format(
        sql.SQL(',').join(sql.Identifier(n, t) for n, t, _ in relations)))
    result = {'v': 1 if legacy else 2, 'method': LEGACY_METHOD if legacy else METHOD, 'tables': {}}
    object_hash = hashlib.sha256()
    references = 0
    for namespace, table, _ in relations:
        relation = namespace + '.' + table
        columns = connection.execute("""SELECT a.attname,format_type(a.atttypid,a.atttypmod),
            a.attnotnull,a.attgenerated,pg_get_expr(d.adbin,d.adrelid)
            FROM pg_attribute a LEFT JOIN pg_attrdef d ON d.adrelid=a.attrelid AND d.adnum=a.attnum
            WHERE a.attrelid=%s::regclass AND a.attnum>0 AND NOT a.attisdropped ORDER BY a.attnum""",
            (relation,)).fetchall()
        constraints = connection.execute("""SELECT conname,pg_get_constraintdef(oid,true)
            FROM pg_constraint WHERE conrelid=%s::regclass ORDER BY conname""", (relation,)).fetchall()
        indexes = connection.execute("""SELECT indexname,indexdef FROM pg_indexes
            WHERE schemaname=%s AND tablename=%s ORDER BY indexname""", (namespace, table)).fetchall()
        schema = {'columns': columns, 'constraints': constraints, 'indexes': indexes}
        if not legacy and relation in VOLATILE_TABLES:
            result['tables'][relation] = {'schema_sha256': fingerprint(schema)}
            continue
        h, count = hashlib.sha256(), 0
        # Sorted fixed-width row hashes preserve duplicate multiplicity, without
        # loading rows/CSV bytea into the host or keeping a full table in Python.
        if legacy:
            # Keep the exact V1 projection for verified historical archives.
            relation_sql = sql.SQL('{} t').format(sql.Identifier(namespace, table))
        else:
            projected = _projection(sql, sql.Identifier(namespace, table), columns)
            relation_sql = sql.SQL('({}) t').format(projected)
        query = sql.SQL('''SELECT h FROM (
            SELECT encode(sha256(convert_to(to_jsonb(t)::text,'UTF8')),'hex') AS h
            FROM {}) hashed ORDER BY h COLLATE "C"''').format(relation_sql)
        with connection.cursor(name='recovery_rows') as cursor:
            cursor.execute(query)
            for (row_hash,) in cursor:
                count += 1
                if count > MAX_ROWS:
                    raise ValueError('Course database facts exceed the row bound.')
                h.update(row_hash.encode('ascii') + b'\n')
        result['tables'][relation] = {'rows': count, 'sha256': h.hexdigest(),
                                    'schema_sha256': fingerprint(schema)}
        references += _objects(connection, sql, namespace, table, columns, legacy, object_hash, read_object,
                               MAX_OBJECT_REFERENCES - references)
    if not legacy:
        result['object_manifest'] = {'references': references, 'sha256': object_hash.hexdigest()}
    return validate(result)


def main():
    import argparse
    import psycopg
    parser = argparse.ArgumentParser()
    parser.add_argument('--hold', action='store_true')
    parser.add_argument('--legacy', action='store_true')
    args = parser.parse_args()
    if os.environ.get('DJANGO_SETTINGS_MODULE') == 'config.settings.g4_maintenance':
        # The schema container supplies the owner credential for this explicit
        # read-only psycopg connection. Do not import its manage.py-only
        # settings to resolve the storage adapter's ordinary runtime options.
        os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings.production'
    try:
        with psycopg.connect(host=os.environ['DB_HOST'], port=os.environ.get('DB_PORT', '5432'),
                             dbname=os.environ['POSTGRES_DB'], user=os.environ['ADC_DATABASE_OWNER'],
                             password=os.environ['ADC_MIGRATION_PASSWORD'], connect_timeout=10) as connection:
            connection.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            facts = collect(connection, legacy=args.legacy)
            snapshot = connection.execute('SELECT pg_export_snapshot()').fetchone()[0] if args.hold else None
            print(canonical({'snapshot': snapshot, 'facts': facts}).decode(), flush=True)
            if args.hold and sys.stdin.readline().strip() != 'DUMP_COMPLETE':
                raise ValueError('Snapshot export was interrupted.')
    except (psycopg.Error, ValueError, OSError, RuntimeError, KeyError):
        # PostgreSQL, TLS and storage exceptions can include SQL or object
        # identifiers. Only a fixed category leaves the maintenance reader.
        print('Recovery snapshot could not be verified.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

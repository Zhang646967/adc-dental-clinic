"""Frozen SQL builders for the additive private-binary migrations."""
from django.db import migrations, models


COMMON_FORWARD = """
CREATE FUNCTION adc_check_private_binary(namespace text, payload bytea, object_key text,
    object_sha text, object_size bigint, expected_sha text, min_size integer,
    max_size integer, magic bytea, empty_ok boolean)
RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT COALESCE(CASE WHEN object_key='' THEN
    object_sha='' AND object_size IS NULL AND (
      (empty_ok AND octet_length(payload)=0) OR
      (octet_length(payload) BETWEEN min_size AND max_size
       AND substring(payload FROM 1 FOR octet_length(magic))=magic
       AND (expected_sha IS NULL OR expected_sha=encode(sha256(payload),'hex'))))
  ELSE
    object_sha ~ '^[a-f0-9]{64}$'
    AND object_key=namespace||'/'||object_sha
    AND object_size BETWEEN min_size AND max_size
    AND (expected_sha IS NULL OR expected_sha=object_sha)
    AND (octet_length(payload)=0 OR (
      octet_length(payload)=object_size
      AND substring(payload FROM 1 FOR octet_length(magic))=magic
      AND object_sha=encode(sha256(payload),'hex')))
  END,false);
$$;

CREATE FUNCTION adc_private_binary_moved(relation_id oid, old_bytes bytea, new_bytes bytea,
    old_key text, new_key text, old_sha text, new_sha text, old_size bigint, new_size bigint)
RETURNS boolean LANGUAGE sql STABLE AS $$
  SELECT COALESCE(
    (SELECT pg_has_role(c.relowner,'USAGE') FROM pg_class c WHERE c.oid=relation_id)
    AND octet_length(old_bytes)>0
    AND (
      (old_key='' AND new_key<>'' AND old_bytes=new_bytes
       AND new_size=octet_length(old_bytes) AND new_sha=encode(sha256(old_bytes),'hex'))
      OR
      (old_key<>'' AND octet_length(new_bytes)=0
       AND (old_key,old_sha,old_size) IS NOT DISTINCT FROM (new_key,new_sha,new_size))
    ),false);
$$;
"""

COMMON_REVERSE = """
DROP FUNCTION adc_private_binary_moved(oid,bytea,bytea,text,text,text,text,bigint,bigint);
DROP FUNCTION adc_check_private_binary(text,bytea,text,text,bigint,text,integer,integer,bytea,boolean);
"""


def add_binary_fields(model_name):
    return [
        migrations.AddField(model_name=model_name, name='storage_key',
                            field=models.CharField(max_length=255, blank=True, default='')),
        migrations.AddField(model_name=model_name, name='storage_sha256',
                            field=models.CharField(max_length=64, blank=True, default='')),
        migrations.AddField(model_name=model_name, name='storage_size',
                            field=models.PositiveBigIntegerField(null=True, blank=True)),
    ]


def valid(namespace, payload, digest='NULL', *, min_size=1, max_size=67108864, pdf=False, empty=False):
    expected = digest if digest == 'NULL' else f'NEW.{digest}'
    magic = "convert_to('%PDF-','UTF8')" if pdf else "''::bytea"
    return (f"adc_check_private_binary('{namespace}',NEW.{payload},NEW.storage_key,NEW.storage_sha256,"
            f"NEW.storage_size,{expected},{min_size},{max_size},{magic},{str(empty).lower()})")


def moved(payload):
    return (f"adc_private_binary_moved(TG_RELID,OLD.{payload},NEW.{payload},OLD.storage_key,NEW.storage_key,"
            "OLD.storage_sha256,NEW.storage_sha256,OLD.storage_size,NEW.storage_size)")


def immutable_fields(*fields):
    return '(NEW.' + ',NEW.'.join(fields) + ') IS NOT DISTINCT FROM (OLD.' + ',OLD.'.join(fields) + ')'


def reverse_check(table, payload):
    return f"""
DO $$ BEGIN
  IF EXISTS(SELECT 1 FROM {table} WHERE storage_key<>'' AND octet_length({payload})=0) THEN
    RAISE EXCEPTION 'External-only binary evidence cannot be removed by schema reversal' USING ERRCODE='23514';
  END IF;
END $$;
"""

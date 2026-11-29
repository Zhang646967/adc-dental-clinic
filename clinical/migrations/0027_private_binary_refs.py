"""Retain published archive and copy evidence in either verified representation."""
from importlib import import_module

from django.db import migrations
from adc_core.private_binary_migration_v1 import add_binary_fields, immutable_fields, moved, reverse_check, valid


def previous_guard(module, name):
    source = import_module(module).SQL
    definition = source[source.index('CREATE FUNCTION ' + name):].split('END $$;', maxsplit=1)[0] + 'END $$;'
    return definition.replace('CREATE FUNCTION', 'CREATE OR REPLACE FUNCTION', 1)


PREVIOUS_ARCHIVE = previous_guard('clinical.migrations.0014_archive_guards', 'adc_archive_package_guard')
PREVIOUS_COPY = previous_guard('clinical.migrations.0016_record_copy_guards', 'adc_copy_file_guard')
ARCHIVE = f"""
CREATE OR REPLACE FUNCTION adc_archive_package_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Published archive bytes and manifests are immutable'; END IF;
 IF NOT {valid('archive-pdf', 'pdf', 'pdf_sha256', min_size=100, pdf=True)} THEN
   RAISE EXCEPTION 'Archive requires its approved source and exact PDF bytes';
 END IF;
 IF TG_OP='UPDATE' THEN
   IF {immutable_fields('id','archive_id','submission_id','number','previous_id','pdf_sha256','manifest','renderer','published_at')}
      AND {moved('pdf')} THEN RETURN NEW; END IF;
   RAISE EXCEPTION 'Published archive bytes and manifests are immutable';
 END IF;
 IF NOT EXISTS(SELECT 1 FROM adc_archive_submission s WHERE s.id=NEW.submission_id AND s.archive_id=NEW.archive_id AND s.state='APPROVED') THEN
   RAISE EXCEPTION 'Archive requires its approved source and exact PDF bytes';
 END IF;
 IF (NEW.previous_id IS NULL AND NEW.number<>1) OR (NEW.previous_id IS NOT NULL AND NOT EXISTS(
   SELECT 1 FROM adc_archive_package WHERE id=NEW.previous_id AND archive_id=NEW.archive_id AND number=NEW.number-1)) THEN
   RAISE EXCEPTION 'Archive package must append to its own previous package';
 END IF;
 RETURN NEW;
END $$;
"""
COPY = f"""
CREATE OR REPLACE FUNCTION adc_copy_file_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Issued copy bytes and manifests are immutable'; END IF;
 IF NOT {valid('record-copy-pdf', 'pdf', 'sha256', min_size=5, pdf=True)} THEN
   RAISE EXCEPTION 'Copy requires its approved scope and exact file digest';
 END IF;
 IF TG_OP='UPDATE' THEN
   IF {immutable_fields('id','request_id','sha256','manifest','renderer','created_at')}
      AND {moved('pdf')} THEN RETURN NEW; END IF;
   RAISE EXCEPTION 'Issued copy bytes and manifests are immutable';
 END IF;
 IF NOT EXISTS(SELECT 1 FROM adc_record_copy_request WHERE id=NEW.request_id AND state='APPROVED')
 OR (NEW.manifest->>'request')::bigint<>NEW.request_id THEN
   RAISE EXCEPTION 'Copy requires its approved scope and exact file digest';
 END IF;
 RETURN NEW;
END $$;
"""
REVERSE = (reverse_check('adc_archive_package', 'pdf') + reverse_check('adc_record_copy_file', 'pdf')
           + PREVIOUS_ARCHIVE + '\n' + PREVIOUS_COPY)


class Migration(migrations.Migration):
    dependencies = [('clinical', '0026_pdf_job_leases'), ('accounts', '0012_private_binary_refs')]
    operations = [*add_binary_fields('archivepackage'), *add_binary_fields('recordcopyfile'),
                  migrations.RunSQL(ARCHIVE + COPY, REVERSE)]

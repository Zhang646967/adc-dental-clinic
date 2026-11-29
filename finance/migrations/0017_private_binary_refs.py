"""Represent the same immutable import evidence in PostgreSQL or private storage."""
from importlib import import_module

from django.db import migrations
from adc_core.private_binary_migration_v1 import add_binary_fields, immutable_fields, moved, reverse_check, valid


# Preserve the independent reviewer and evidence branches from 0016 verbatim.
PREVIOUS = import_module('finance.migrations.0016_review_operation_id')._REVIEW_GUARD
START = PREVIOUS.index(" ELSIF TG_TABLE_NAME='adc_statement_batch' THEN")
END = PREVIOUS.index(" ELSIF TG_TABLE_NAME='adc_statement_line' THEN", START)
STATEMENT = f"""
 ELSIF TG_TABLE_NAME='adc_statement_batch' THEN
   IF NOT {valid('statement-source', 'source_bytes', 'digest', max_size=2097152)} OR NEW.parser_version<>'csv-v1' OR
      jsonb_typeof(NEW.normalized_rows)<>'array' OR jsonb_array_length(NEW.normalized_rows) NOT BETWEEN 1 AND 1000 THEN
     RAISE EXCEPTION 'invalid bounded statement evidence' USING ERRCODE='23514'; END IF;
   IF TG_OP='INSERT' THEN
     IF NEW.state<>'DRAFT' THEN RAISE EXCEPTION 'statement starts as a private draft' USING ERRCODE='23514'; END IF;
   ELSE
     IF {moved('source_bytes')} AND
        {immutable_fields('id','account_id','created_by_id','created_at','digest','parser_version','normalized_rows',
          'state','operation_id','imported_at','new_count','skipped_count')} THEN
       RETURN NEW;
     END IF;
     IF OLD.state<>'DRAFT' OR NEW.state<>'IMPORTED' OR NEW.new_count+NEW.skipped_count<>jsonb_array_length(NEW.normalized_rows) OR
        NEW.imported_at<NEW.created_at OR NOT ({immutable_fields('id','account_id','created_by_id','created_at','digest',
          'parser_version','normalized_rows','source_bytes','storage_key','storage_sha256','storage_size')}) THEN
       RAISE EXCEPTION 'statement source and accepted batches are immutable' USING ERRCODE='23514'; END IF;
   END IF;
"""
FORWARD = PREVIOUS[:START] + STATEMENT + PREVIOUS[END:]
REVERSE = reverse_check('adc_statement_batch', 'source_bytes') + PREVIOUS


class Migration(migrations.Migration):
    dependencies = [('finance', '0016_review_operation_id'), ('accounts', '0012_private_binary_refs')]
    operations = [*add_binary_fields('statementbatch'), migrations.RunSQL(FORWARD, REVERSE)]

"""Retain the exact regulatory source without reopening any catalogue decision."""
from importlib import import_module

from django.db import migrations
from adc_core.private_binary_migration_v1 import add_binary_fields, immutable_fields, moved, reverse_check, valid


previous = import_module('insurance.migrations.0002_remove_policycatalogue_insurance_policy_version_and_more')
PREVIOUS = previous.HEADER + previous.INSERT_GUARD + previous.UPDATE_GUARD
REPRESENTATION = f"""
 IF TG_TABLE_NAME='adc_insurance_catalogue' AND TG_OP<>'DELETE' THEN
   IF NOT {valid('insurance-source', 'original_bytes', 'source_digest')} THEN
     RAISE EXCEPTION 'Invalid immutable catalogue source representation' USING ERRCODE='23514';
   END IF;
   IF TG_OP='UPDATE' AND {moved('original_bytes')} AND
      {immutable_fields('id','state','revision','prepared_at','reviewed_at','review_reason','prepared_by_id',
        'reviewed_by_id','region','version_code','notice','effective_on','source_url','attachment_url',
        'source_format','parser_version','source_digest','review_attempt','previous_id','normalized_digest',
        'normalized_rows','source_summary')} THEN
     RETURN NEW;
   END IF;
 END IF;
"""
FORWARD = previous.HEADER + REPRESENTATION + previous.INSERT_GUARD + previous.UPDATE_GUARD
REVERSE = reverse_check('adc_insurance_catalogue', 'original_bytes') + PREVIOUS


class Migration(migrations.Migration):
    dependencies = [('insurance', '0004_cancellationrequest_cancellationreview_and_more'), ('accounts', '0012_private_binary_refs')]
    operations = [*add_binary_fields('policycatalogue'), migrations.RunSQL(FORWARD, REVERSE)]

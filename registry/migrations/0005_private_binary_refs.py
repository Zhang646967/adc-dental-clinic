"""Retain profile media content and authorize owner-only representation changes."""
from django.db import migrations
from adc_core.private_binary_migration_v1 import add_binary_fields, immutable_fields, moved, reverse_check, valid


FORWARD = f"""
CREATE FUNCTION adc_profile_private_image_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='DELETE' THEN
   RAISE EXCEPTION 'audit events are append-only for normal DML' USING ERRCODE='23514';
 END IF;
 IF NOT {valid('profile-image', 'image', 'digest', max_size=1048576)} THEN
   RAISE EXCEPTION 'Invalid retained profile image representation' USING ERRCODE='23514';
 END IF;
 IF TG_OP='UPDATE' AND NOT (
    {immutable_fields('id', 'profile_id', 'digest', 'width', 'height', 'alt_text', 'uploaded_by_id', 'created_at')}
    AND {moved('image')}) THEN
   RAISE EXCEPTION 'audit events are append-only for normal DML' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
DROP TRIGGER profile_media_history ON adc_profile_media;
CREATE TRIGGER profile_media_history BEFORE INSERT OR UPDATE OR DELETE ON adc_profile_media
FOR EACH ROW EXECUTE FUNCTION adc_profile_private_image_guard();
"""

REVERSE = reverse_check('adc_profile_media', 'image') + """
DROP TRIGGER profile_media_history ON adc_profile_media;
DROP FUNCTION adc_profile_private_image_guard();
CREATE TRIGGER profile_media_history BEFORE UPDATE OR DELETE ON adc_profile_media
FOR EACH ROW EXECUTE FUNCTION adc_protect_audit();
"""


class Migration(migrations.Migration):
    dependencies = [('registry', '0004_clinic_module_activation'), ('accounts', '0012_private_binary_refs')]
    operations = [*add_binary_fields('profilemedia'), migrations.RunSQL(FORWARD, REVERSE)]

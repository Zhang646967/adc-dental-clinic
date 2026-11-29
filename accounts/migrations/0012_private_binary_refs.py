"""Add private QR references while preserving the original ticket state protocol."""
from django.db import migrations
from adc_core.private_binary_migration_v1 import (
    COMMON_FORWARD, COMMON_REVERSE, add_binary_fields, moved, reverse_check, valid,
)


FORWARD = COMMON_FORWARD + f"""
CREATE FUNCTION adc_web_login_private_image_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NOT {valid('web-login-qr', 'image', max_size=1048576, empty=True)} THEN
   RAISE EXCEPTION 'Invalid private QR image representation' USING ERRCODE='23514';
 END IF;
 IF TG_OP='UPDATE' AND
    (NEW.image,NEW.storage_key,NEW.storage_sha256,NEW.storage_size) IS DISTINCT FROM
    (OLD.image,OLD.storage_key,OLD.storage_sha256,OLD.storage_size) AND
    NOT (OLD.storage_key='' AND octet_length(OLD.image)=0) AND NOT {moved('image')} THEN
   RAISE EXCEPTION 'Existing QR image content cannot be replaced' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER web_login_private_image BEFORE INSERT OR UPDATE ON adc_web_login_ticket
FOR EACH ROW EXECUTE FUNCTION adc_web_login_private_image_guard();
"""

REVERSE = reverse_check('adc_web_login_ticket', 'image') + """
DROP TRIGGER web_login_private_image ON adc_web_login_ticket;
DROP FUNCTION adc_web_login_private_image_guard();
""" + COMMON_REVERSE


class Migration(migrations.Migration):
    dependencies = [('accounts', '0011_mfa_and_session_epoch')]
    operations = [*add_binary_fields('webloginticket'), migrations.RunSQL(FORWARD, REVERSE)]

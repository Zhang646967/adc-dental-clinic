"""RFC 6238 and storage protection for local authenticator credentials."""

import base64
import binascii
import hmac
import secrets
import struct

from django.conf import settings
from django.views.decorators.debug import sensitive_variables


TIME_STEP_SECONDS = 30
SECRET_BYTES = 20
NONCE_BYTES = 24
TAG_BYTES = 32
RECOVERY_GROUPS = 8
ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'


@sensitive_variables()
def totp_code(secret, step, *, digits=6):
    digest = hmac.digest(secret, struct.pack('!Q', step), 'sha1')
    offset = digest[-1] & 15
    number = struct.unpack_from('!I', digest, offset)[0] & 0x7fffffff
    return str(number % (10 ** digits)).zfill(digits)


@sensitive_variables()
def matching_step(secret, code, step, last_used_step=None):
    if len(code) != 6 or not code.isascii() or not code.isdecimal():
        return None
    matched = [candidate for candidate in range(max(0, step - 1), step + 2)
               if hmac.compare_digest(totp_code(secret, candidate), code)]
    if not matched or (last_used_step is not None and matched[0] <= last_used_step):
        return None
    return matched[-1]


@sensitive_variables()
def _key(secret, purpose):
    return hmac.digest(secret.encode(), b'adc/mfa/v1/' + purpose, 'sha256')


@sensitive_variables()
def _stream(root_key, user_id, nonce):
    return hmac.digest(_key(root_key, b'secret-stream'), struct.pack('!Q', user_id) + nonce, 'sha256')


@sensitive_variables()
def _tag(root_key, user_id, body):
    return hmac.digest(_key(root_key, b'secret-tag'), struct.pack('!Q', user_id) + body, 'sha256')


@sensitive_variables()
def encrypt_secret(secret, user_id):
    if len(secret) != SECRET_BYTES:
        raise ValueError('Unexpected authenticator secret size.')
    nonce = secrets.token_bytes(NONCE_BYTES)
    stream = _stream(settings.SECRET_KEY, user_id, nonce)
    body = nonce + bytes(value ^ mask for value, mask in zip(secret, stream))
    return 'v1.' + base64.urlsafe_b64encode(body + _tag(settings.SECRET_KEY, user_id, body)).decode()


@sensitive_variables()
def decrypt_secret(envelope, user_id):
    if not envelope.startswith('v1.'):
        raise ValueError('Unrecognized authenticator secret format.')
    try:
        raw = base64.b64decode(envelope[3:], altchars=b'-_', validate=True)
    except (ValueError, binascii.Error):
        raise ValueError('Unrecognized authenticator secret format.') from None
    if len(raw) != NONCE_BYTES + SECRET_BYTES + TAG_BYTES:
        raise ValueError('Unrecognized authenticator secret format.')
    body, tag = raw[:-TAG_BYTES], raw[-TAG_BYTES:]
    for root_key in [settings.SECRET_KEY, *settings.SECRET_KEY_FALLBACKS]:
        if hmac.compare_digest(_tag(root_key, user_id, body), tag):
            nonce, ciphertext = body[:NONCE_BYTES], body[NONCE_BYTES:]
            return bytes(value ^ mask for value, mask in zip(ciphertext, _stream(root_key, user_id, nonce)))
    raise ValueError('Authenticator secret integrity check failed.')


@sensitive_variables()
def manual_secret(secret):
    return base64.b32encode(secret).decode()


@sensitive_variables()
def make_recovery_code():
    raw = base64.b32encode(secrets.token_bytes(10)).decode()
    return '-'.join(raw[index:index + 4] for index in range(0, len(raw), 4))


@sensitive_variables()
def recovery_hash(code, salt=None):
    normalized = code.replace('-', '').replace(' ', '').upper()
    if len(normalized) != 16 or any(char not in ALPHABET for char in normalized):
        return ''
    salt = salt or secrets.token_hex(16)
    digest = hmac.digest(bytes.fromhex(salt), b'adc/mfa/v1/recovery/' + normalized.encode(), 'sha256')
    return salt + '$' + digest.hex()

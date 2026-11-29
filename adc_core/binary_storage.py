"""Storage projection shared by all six legacy bytea columns."""
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest

from django.conf import settings
from django.db import models
from django.views.decorators.debug import sensitive_variables

@dataclass(frozen=True)
class BinarySpec:
    model: str
    field: str
    namespace: str
    content_type: str
    digest_field: str = ''
    may_be_empty: bool = False
    min_size: int = 1
    max_size: int = 64 * 1024 * 1024
    prefix: bytes = b''


WEB_QR = BinarySpec('accounts.webloginticket', 'image', 'web-login-qr', 'image/png', may_be_empty=True, max_size=1024 * 1024)
PROFILE_IMAGE = BinarySpec('registry.profilemedia', 'image', 'profile-image', 'image/jpeg', 'digest', max_size=1024 * 1024)
INSURANCE_SOURCE = BinarySpec('insurance.policycatalogue', 'original_bytes', 'insurance-source', 'application/msword', 'source_digest')
STATEMENT_SOURCE = BinarySpec('finance.statementbatch', 'source_bytes', 'statement-source', 'text/csv', 'digest', max_size=2 * 1024 * 1024)
ARCHIVE_PDF = BinarySpec('clinical.archivepackage', 'pdf', 'archive-pdf', 'application/pdf', 'pdf_sha256', min_size=100, prefix=b'%PDF-')
RECORD_COPY_PDF = BinarySpec('clinical.recordcopyfile', 'pdf', 'record-copy-pdf', 'application/pdf', 'sha256', min_size=5, prefix=b'%PDF-')
BINARY_MODELS = (WEB_QR, PROFILE_IMAGE, INSURANCE_SOURCE, STATEMENT_SOURCE, ARCHIVE_PDF, RECORD_COPY_PDF)
BY_MODEL = {spec.model: spec for spec in BINARY_MODELS}
STORAGE_FIELDS = ('storage_key', 'storage_sha256', 'storage_size')


class PrivateBinaryFields(models.Model):
    storage_key = models.CharField(max_length=255, blank=True, default='')
    storage_sha256 = models.CharField(max_length=64, blank=True, default='')
    storage_size = models.PositiveBigIntegerField(null=True, blank=True)

    class Meta:
        abstract = True


def _invalid():
    from adc_core.storage import StorageError
    return StorageError('文件暂不可用，无法核验其完整性。')


def _digest(payload):
    return sha256(payload).hexdigest()


def _check_reference(spec, key, checksum, length):
    if (type(length) is not int or not spec.min_size <= length <= spec.max_size or len(checksum) != 64 or
            any(char not in '0123456789abcdef' for char in checksum) or
            key != f'{spec.namespace}/{checksum}'):
        raise _invalid()


@sensitive_variables()
def reference_for(spec, payload, content_type=None):
    """Publish a deterministic private object before any row refers to it."""
    from adc_core.storage import put_bytes
    if not spec.min_size <= len(payload) <= spec.max_size or not payload.startswith(spec.prefix):
        raise _invalid()
    if spec is WEB_QR:
        content_type = 'image/jpeg' if payload[:3] == b'\xff\xd8\xff' else 'image/png'
    ref = put_bytes(spec.namespace, payload, content_type or spec.content_type)
    _check_reference(spec, ref.storage_key, ref.sha256, ref.size_bytes)
    if ref.size_bytes != len(payload) or not compare_digest(ref.sha256, _digest(payload)):
        raise _invalid()
    return {'storage_key': ref.storage_key, 'storage_sha256': ref.sha256, 'storage_size': ref.size_bytes}


@sensitive_variables()
def write_binary(spec, payload, content_type=None):
    payload = bytes(payload)
    if not settings.ADC_OBJECT_STORAGE_ENABLED:
        return {spec.field: payload}
    result = reference_for(spec, payload, content_type)
    result[spec.field] = payload if settings.ADC_OBJECT_STORAGE_DUAL_WRITE else b''
    return result


@sensitive_variables()
def read_binary(row):
    from adc_core.storage import get_bytes
    spec = BY_MODEL[row._meta.label_lower]
    digest = getattr(row, spec.digest_field) if spec.digest_field else None
    key = row.storage_key
    if key:
        _check_reference(spec, key, row.storage_sha256, row.storage_size)
        if digest is not None and not compare_digest(digest, row.storage_sha256):
            raise _invalid()
        payload = get_bytes(key, row.storage_sha256)
        if len(payload) != row.storage_size or not payload.startswith(spec.prefix):
            raise _invalid()
        return payload
    if row.storage_sha256 or row.storage_size is not None:
        raise _invalid()
    payload = bytes(getattr(row, spec.field))
    if not payload and spec.may_be_empty:
        return payload
    if (not spec.min_size <= len(payload) <= spec.max_size or not payload.startswith(spec.prefix) or
            (digest is not None and not compare_digest(digest, _digest(payload)))):
        raise _invalid()
    return payload


def binary_size(row):
    spec = BY_MODEL[row._meta.label_lower]
    if row.storage_key:
        _check_reference(spec, row.storage_key, row.storage_sha256, row.storage_size)
        return row.storage_size
    return len(getattr(row, spec.field))

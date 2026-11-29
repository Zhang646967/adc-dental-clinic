"""Content-addressed private object storage. Callers retain authorization."""
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
import os
from pathlib import Path
import re
import stat
from uuid import uuid4

from django.conf import settings
from django.views.decorators.debug import sensitive_variables

from adc_core.rules import RuleError


MAX_OBJECT_BYTES = 64 * 1024 * 1024
NAMESPACE = re.compile(r'[a-z0-9][a-z0-9-]{0,47}')
DIGEST = re.compile(r'[0-9a-f]{64}')
CONTENT_TYPE = re.compile(r'[a-z0-9][a-z0-9.+-]{0,63}/[a-z0-9][a-z0-9.+-]{0,63}')


class StorageError(RuleError):
    """The object is inaccessible or inconsistent with its expected identity."""


@dataclass(frozen=True)
class ObjectReference:
    storage_key: str
    sha256: str
    size_bytes: int


def _error():
    return StorageError('私有文件不可读取或校验未通过，请联系门店。')


def _split(storage_key):
    if not isinstance(storage_key, str):
        raise _error()
    namespace, _, digest = storage_key.partition('/')
    if not NAMESPACE.fullmatch(namespace) or not DIGEST.fullmatch(digest):
        raise _error()
    return namespace, digest


def _check_folder(info):
    if not stat.S_ISDIR(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o700 or info.st_uid != os.geteuid():
        raise _error()


@contextmanager
def _namespace_folder(namespace, *, create=False):
    root = Path(settings.ADC_OBJECT_STORAGE_ROOT)
    if not root.is_absolute():
        raise _error()
    try:
        canonical = root.resolve()
    except RuntimeError:
        raise _error() from None
    public = [settings.STATIC_ROOT, settings.MEDIA_ROOT, *(settings.STATICFILES_DIRS or [])]
    for path in public:
        if path:
            published = Path(path).resolve()
            if canonical.is_relative_to(published) or published.is_relative_to(canonical):
                raise _error()
    if create:
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    parent = os.open(root, flags)
    try:
        _check_folder(os.fstat(parent))
        if create:
            try:
                os.mkdir(namespace, mode=0o700, dir_fd=parent)
                os.fsync(parent)
            except FileExistsError:
                pass
        folder = os.open(namespace, flags, dir_fd=parent)
        try:
            _check_folder(os.fstat(folder))
            yield folder
        finally:
            os.close(folder)
    finally:
        os.close(parent)


@sensitive_variables()
def _read(folder, digest):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open(digest, flags, dir_fd=folder)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600
                or info.st_uid != os.geteuid() or info.st_nlink != 1 or info.st_size > MAX_OBJECT_BYTES):
            raise _error()
        return stream.read(MAX_OBJECT_BYTES + 1)


@sensitive_variables()
def _local_put(namespace, digest, data):
    with _namespace_folder(namespace, create=True) as folder:
        try:
            retained = _read(folder, digest)
        except FileNotFoundError:
            retained = None
        if retained is not None:
            if not compare_digest(sha256(retained).hexdigest(), digest):
                raise _error()
            return
        name = '.tmp-' + uuid4().hex
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=folder)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, digest, src_dir_fd=folder, dst_dir_fd=folder)
            os.fsync(folder)
        finally:
            try:
                os.unlink(name, dir_fd=folder)
            except FileNotFoundError:
                pass


@sensitive_variables()
def put_bytes(namespace, data, content_type):
    if (not isinstance(namespace, str) or not NAMESPACE.fullmatch(namespace)
            or type(data) is not bytes or not 1 <= len(data) <= MAX_OBJECT_BYTES
            or not isinstance(content_type, str) or not CONTENT_TYPE.fullmatch(content_type)):
        raise _error()
    digest = sha256(data).hexdigest()
    key = namespace + '/' + digest
    try:
        if settings.ADC_OBJECT_STORAGE_BACKEND == 'local_private':
            _local_put(namespace, digest, data)
        elif settings.ADC_OBJECT_STORAGE_BACKEND == 's3_compatible':
            from adc_core.storage_s3 import request

            if request('PUT', key, MAX_OBJECT_BYTES, data=data, content_type=content_type) == 412:
                get_bytes(key, digest)
        else:
            raise _error()
    except OSError:
        raise _error() from None
    return ObjectReference(key, digest, len(data))


@sensitive_variables()
def get_bytes(storage_key, expected_sha256):
    namespace, digest = _split(storage_key)
    if not isinstance(expected_sha256, str) or not DIGEST.fullmatch(expected_sha256) or not compare_digest(digest, expected_sha256):
        raise _error()
    try:
        if settings.ADC_OBJECT_STORAGE_BACKEND == 'local_private':
            with _namespace_folder(namespace) as folder:
                data = _read(folder, digest)
        elif settings.ADC_OBJECT_STORAGE_BACKEND == 's3_compatible':
            from adc_core.storage_s3 import request

            data = request('GET', storage_key, MAX_OBJECT_BYTES)
        else:
            raise _error()
    except OSError:
        raise _error() from None
    if not 1 <= len(data) <= MAX_OBJECT_BYTES or not compare_digest(sha256(data).hexdigest(), digest):
        raise _error()
    return data

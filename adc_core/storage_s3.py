"""Private S3 REST requests with signed payloads and pinned TLS destinations."""
from datetime import datetime, timezone
from hashlib import sha256
import hmac
from http.client import HTTPException, HTTPSConnection
import ipaddress
import re
import socket
import ssl
from urllib.parse import quote, urlsplit

from django.conf import settings
from django.views.decorators.debug import sensitive_variables

from adc_core.storage import StorageError, _error


DNS = re.compile(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,62}')
BUCKET = re.compile(r'[a-z0-9][a-z0-9-]{1,61}[a-z0-9]')
PRIVATE = tuple(map(ipaddress.ip_network, ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', 'fc00::/7')))


def _addresses(host, port, allowed_networks):
    result = set()
    for _, _, _, _, destination in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM):
        address = ipaddress.ip_address(destination[0])
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
            address = address.ipv4_mapped
        if (address.is_multicast or address.is_loopback or address.is_link_local or address.is_unspecified
                or not (address.is_global or any(address in net for net in allowed_networks))):
            raise _error()
        result.add(address)
    if not result or len(result) > 16:
        raise _error()
    return sorted(result, key=lambda value: (value.version, value))


def _origin():
    origin = urlsplit(settings.ADC_OBJECT_STORAGE_ENDPOINT)
    host, port = origin.hostname or '', origin.port or 443
    allowed = settings.ADC_OBJECT_STORAGE_ALLOWED_HOSTS
    if (origin.scheme != 'https' or not DNS.fullmatch(host) or host not in allowed
            or origin.username is not None or origin.password is not None
            or origin.path not in ('', '/') or origin.query or origin.fragment or origin.port == 0
            or any(char.isspace() for char in settings.ADC_OBJECT_STORAGE_ENDPOINT)):
        raise _error()
    networks = tuple(ipaddress.ip_network(value) for value in settings.ADC_OBJECT_STORAGE_PRIVATE_CIDRS)
    if any(not any(net.version == region.version and net.subnet_of(region) for region in PRIVATE) for net in networks):
        raise _error()
    return host, port, _addresses(host, port, networks)


class PinnedHTTPS(HTTPSConnection):
    def __init__(self, host, port, address, context):
        super().__init__(host, port, context=context, timeout=10)
        self.address, self.context = address, context

    def connect(self):
        raw = socket.create_connection((str(self.address), self.port), self.timeout)
        try:
            self.sock = self.context.wrap_socket(raw, server_hostname=self.host)
        except BaseException:
            raw.close()
            raise


@sensitive_variables()
def _authorization(method, path, headers, payload_hash, key_id, secret, region, date):
    fields = sorted(headers)
    signed = ';'.join(fields)
    canonical_headers = ''.join(f'{name}:{headers[name]}\n' for name in fields)
    canonical = '\n'.join((method, path, '', canonical_headers, signed, payload_hash))
    scope = f'{date[:8]}/{region}/s3/aws4_request'
    message = '\n'.join(('AWS4-HMAC-SHA256', date, scope, sha256(canonical.encode()).hexdigest()))
    signing_key = ('AWS4' + secret).encode()
    for piece in (date[:8], region, 's3', 'aws4_request'):
        signing_key = hmac.digest(signing_key, piece.encode(), 'sha256')
    signature = hmac.new(signing_key, message.encode(), 'sha256').hexdigest()
    return f'AWS4-HMAC-SHA256 Credential={key_id}/{scope}, SignedHeaders={signed}, Signature={signature}'


@sensitive_variables()
def request(method, key, byte_limit, *, data=None, content_type=None):
    try:
        host, port, addresses = _origin()
        bucket = settings.ADC_OBJECT_STORAGE_BUCKET
        region = settings.ADC_OBJECT_STORAGE_REGION
        key_id = settings.ADC_OBJECT_STORAGE_ACCESS_KEY
        secret = settings.ADC_OBJECT_STORAGE_SECRET_KEY
        session = settings.ADC_OBJECT_STORAGE_SESSION_TOKEN
        if (not BUCKET.fullmatch(bucket) or not re.fullmatch(r'[a-z0-9-]{1,32}', region)
                or not re.fullmatch(r'[a-zA-Z0-9_.-]{1,128}', key_id) or not secret
                or any(ord(char) < 33 or ord(char) > 126 for char in secret + session)):
            raise _error()
        date = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        path = '/' + bucket + '/' + quote(key, safe='/-_.~')
        payload_hash = sha256(data or b'').hexdigest()
        headers = {'host': host if port == 443 else f'{host}:{port}',
                   'x-amz-content-sha256': payload_hash, 'x-amz-date': date}
        if session:
            headers['x-amz-security-token'] = session
        if method == 'PUT':
            headers.update({'content-type': content_type, 'if-none-match': '*'})
        headers['authorization'] = _authorization(method, path, headers, payload_hash, key_id, secret, region, date)
        context = ssl.create_default_context(cafile=settings.ADC_OBJECT_STORAGE_CA_FILE or None)
        # A typed DNS allowlist is evaluated once; transport dials the vetted IP,
        # still verifying TLS against the configured hostname. No redirects.
        conn = PinnedHTTPS(host, port, addresses[0], context)
        try:
            conn.request(method, path, body=data, headers=headers)
            with conn.getresponse() as response:
                if method == 'PUT' and response.status in (200, 201, 204, 412):
                    return response.status
                if method == 'GET' and response.status == 200:
                    return response.read(byte_limit + 1)
        finally:
            conn.close()
    except StorageError:
        raise
    except (HTTPException, OSError, ValueError):
        raise _error() from None
    raise _error()

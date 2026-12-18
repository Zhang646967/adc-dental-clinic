"""Shared failure budget for account-password sign-in across web workers."""
from dataclasses import dataclass
from ipaddress import ip_address
from unicodedata import normalize

from django.conf import settings
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.db import connection, transaction
from django.dispatch import receiver
from django.shortcuts import render
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables

# Keep failure accounting in PostgreSQL under the existing transaction lock.
# Shared cache eviction and expiry cannot reset a password-failure budget.

# Wave 1 reuses this table without a migration. T4-02 moves it to shared cache.
from assistants.models import UsageBucket


LIMIT = 10
WINDOW_SECONDS = 600
PREFIX = 'pwd:v1:'
EXPIRY_PREFIX = 'pwd:exp:v1:'
MESSAGE = '账号或密码核对次数过多，请稍后再试。'


@dataclass
class PasswordAttempt:
    failed: bool = False
    logged_in: bool = False


@receiver(user_login_failed, dispatch_uid='adc.password_limits.failed')
@sensitive_variables()
def _record_failure(sender, request=None, **kwargs):
    attempt = getattr(request, '_adc_password_attempt', None)
    if attempt is not None:
        attempt.failed = True


@receiver(user_logged_in, dispatch_uid='adc.password_limits.logged_in')
def _record_login(sender, request, **kwargs):
    attempt = getattr(request, '_adc_password_attempt', None)
    if attempt is not None:
        attempt.logged_in = True


def _canonical_ip(value):
    ip = ip_address(value)
    return getattr(ip, 'ipv4_mapped', None) or ip


def client_ip(request, *, missing_remote_default='', strict=False):
    raw_peer = request.META.get('REMOTE_ADDR', missing_remote_default)
    try:
        peer = _canonical_ip(raw_peer)
    except ValueError:
        if strict:
            raise
        return 'unknown'
    address = str(peer)
    # G4 keeps the web port off the host and overwrites the header at its TLS
    # proxy. A public direct peer cannot override its address with a header.
    if getattr(settings, 'SECURE_PROXY_SSL_HEADER', None) and peer.is_private:
        header = request.META.get('HTTP_X_ADC_CLIENT_IP')
        if header:
            try:
                address = str(_canonical_ip(header))
            except ValueError:
                if strict:
                    raise
    return address


@sensitive_variables()
def _scope(request, credentials=None):
    username, password = credentials if credentials is not None else (
        request.POST.get('username', ''), request.POST.get('password', ''),
    )
    username = username.strip()
    if not username or not password:
        return None
    # Django's username field also avoids Unicode normalization on oversized inputs.
    if len(username) > 150:
        return None
    username = normalize('NFKC', username).casefold()
    address = client_ip(request)
    return salted_hmac('adc.password-login.v1', f'{username}\0{address}', algorithm='sha256').hexdigest()[:48]


def _bucket_key(scope, second):
    return f'{PREFIX}{scope}:{second:012d}'


def _retire_expired(cutoff):
    # Time-first pointers let cleanup find expired buckets across accounts by
    # index range, including accounts that never attempt another login.
    buckets = UsageBucket.objects
    expiry = buckets.filter(key__gte=EXPIRY_PREFIX, key__lt=f'{EXPIRY_PREFIX}{cutoff:012d}:')
    keys = list(expiry.order_by('key').select_for_update(skip_locked=True).values_list('key', flat=True)[:32])
    if not keys:
        return
    pointers = {}
    for key in keys:
        second, scope = key[len(EXPIRY_PREFIX):].split(':', 1)
        pointers[_bucket_key(scope, int(second))] = key
    expired = buckets.filter(key__in=pointers)
    expired_ids = list(expired.select_for_update(skip_locked=True).values_list('pk', flat=True))
    if expired_ids:
        buckets.filter(pk__in=expired_ids).delete()
    # Keep pointers for buckets skipped because another transaction holds them.
    remaining = set(expired.values_list('key', flat=True))
    buckets.filter(key__in=[key for bucket, key in pointers.items() if bucket not in remaining]).delete()


def _too_many(request, retry_after):
    if request.path_info.startswith('/api/mini/v1/'):
        from portal.mini_api import result
        response = result(request, status=429, code='LOGIN_THROTTLED', message=MESSAGE)
    else:
        response = render(request, 'workspaces/error.html', {'problem': MESSAGE}, status=429)
        response['Cache-Control'] = 'no-store'
    response['Retry-After'] = str(max(1, retry_after))
    return response


@sensitive_post_parameters()
@csrf_protect
@sensitive_variables()
def guard_password_login(request, dispatch, *, route, credentials=None):
    if route == 'portal_login' and request.POST.get('action') in ('send', 'confirm'):
        return dispatch(request)
    scope = _scope(request, credentials)
    if scope is None:
        return dispatch(request)
    # Only this login path takes the namespaced advisory lock. Business account
    # and workspace locks remain inside the existing view in their original order.
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_xact_lock(%s)', [int.from_bytes(bytes.fromhex(scope[:16]), 'big', signed=True)])
        now = int(timezone.now().timestamp())
        cutoff = now - WINDOW_SECONDS + 1
        buckets = UsageBucket.objects
        recent = buckets.filter(key__gte=_bucket_key(scope, cutoff), key__lte=_bucket_key(scope, now)).order_by('key')
        counts = list(recent.values_list('key', 'used'))
        failures = sum(count for _, count in counts)
        oldest = int(counts[0][0].rsplit(':', 1)[1]) if counts else now
        if failures >= LIMIT:
            return _too_many(request, oldest + WINDOW_SECONDS - now)

        attempt = PasswordAttempt()
        request._adc_password_attempt = attempt
        try:
            response = dispatch(request)
        finally:
            del request._adc_password_attempt
        if attempt.logged_in and response.status_code < 400:
            if counts:
                recent.delete()
        elif attempt.failed and response.status_code < 500:
            bucket, created = buckets.get_or_create(key=_bucket_key(scope, now))
            bucket.used += 1
            bucket.save(update_fields=['used'])
            if created:
                buckets.get_or_create(key=f'{EXPIRY_PREFIX}{now:012d}:{scope}')
            _retire_expired(cutoff)
            if failures + 1 >= LIMIT:
                return _too_many(request, oldest + WINDOW_SECONDS - now)
        return response

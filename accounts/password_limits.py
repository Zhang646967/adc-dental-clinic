"""Shared failure budget for account-password sign-in across web workers."""
from dataclasses import dataclass
from ipaddress import ip_address
from unicodedata import normalize

from django.conf import settings
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.db import connection, transaction
from django.dispatch import receiver
from django.http import HttpResponse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables

from assistants.models import UsageBucket


LIMIT = 10
WINDOW_SECONDS = 600
PREFIX = 'password-login:v1:'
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


@sensitive_variables()
def _scope(request):
    username = request.POST.get('username', '').strip()
    if not username or not request.POST.get('password'):
        return None
    # Django's username field also avoids Unicode normalization on oversized inputs.
    if len(username) > 150:
        return None
    username = normalize('NFKC', username).casefold()
    try:
        peer = ip_address(request.META.get('REMOTE_ADDR', ''))
    except ValueError:
        address = 'unknown'
    else:
        address = str(peer)
        # G4 keeps the web port off the host and overwrites the header at its TLS
        # proxy. A public direct peer cannot override its address with a header.
        if settings.SECURE_PROXY_SSL_HEADER and peer.is_private:
            try:
                address = str(ip_address(request.META.get('HTTP_X_ADC_CLIENT_IP', '')))
            except ValueError:
                pass
    return salted_hmac('adc.password-login.v1', f'{username}\0{address}', algorithm='sha256').hexdigest()


def _time_key(second):
    return f'{PREFIX}{second:012d}:'


def _too_many(request, retry_after):
    if request.path_info.startswith('/api/mini/v1/'):
        from portal.mini_api import result
        response = result(request, status=429, code='LOGIN_THROTTLED', message=MESSAGE)
    else:
        response = HttpResponse(MESSAGE, status=429, content_type='text/plain; charset=utf-8')
        response['Cache-Control'] = 'no-store'
    response['Retry-After'] = str(max(1, retry_after))
    return response


@sensitive_post_parameters()
@csrf_protect
@sensitive_variables()
def guard_password_login(request, dispatch, *, route):
    if route == 'portal_login' and request.POST.get('action') in ('send', 'confirm'):
        return dispatch(request)
    scope = _scope(request)
    if scope is None:
        return dispatch(request)
    # Only this login path takes the namespaced advisory lock. Business account
    # and workspace locks remain inside the existing view in their original order.
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_xact_lock(%s)', [int.from_bytes(bytes.fromhex(scope[:16]), 'big', signed=True)])
        now = int(timezone.now().timestamp())
        cutoff = _time_key(now - WINDOW_SECONDS + 1)
        buckets = UsageBucket.objects.filter(key__startswith=PREFIX)
        recent = buckets.filter(key__gte=cutoff, key__endswith=f':{scope}').order_by('key')
        counts = list(recent.values_list('key', 'used'))
        failures = sum(count for _, count in counts)
        oldest = int(counts[0][0][len(PREFIX):].split(':', 1)[0]) if counts else now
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
            key = _time_key(now) + scope
            bucket, _ = buckets.get_or_create(key=key)
            bucket.used += 1
            bucket.save(update_fields=['used'])
            # Retire bounded batches of old, namespaced records as the budget
            # is used. Concurrent attempts can skip rows held for cleanup.
            expired = buckets.filter(key__lt=cutoff).order_by('key')
            expired_ids = list(expired.select_for_update(skip_locked=True).values_list('pk', flat=True)[:32])
            if expired_ids:
                buckets.filter(pk__in=expired_ids).delete()
            if failures + 1 >= LIMIT:
                return _too_many(request, oldest + WINDOW_SECONDS - now)
        return response

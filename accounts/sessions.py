"""Epochs bind authentication to the current account and workspace generation."""
from django.contrib.auth import SESSION_KEY as AUTH_USER_KEY, logout, update_session_auth_hash
from django.db import connection
from django.db.models import F
from django.utils import timezone

EPOCH_KEY = 'adc_session_epoch'
MFA_EPOCH_KEY = 'adc_mfa_verified_epoch'
LOGIN_CHANNEL_KEY = 'adc_mfa_login_channel'


def mark_login(sender, request, user, **kwargs):
    request.session[EPOCH_KEY] = user.session_epoch
    request.session.pop(MFA_EPOCH_KEY, None)
    request.session.pop(LOGIN_CHANNEL_KEY, None)
    request.session.pop('adc_mfa_enrollment', None)
    request.session.pop('adc_workspace_id', None)


def expire_stale_session(request):
    was_authenticated = AUTH_USER_KEY in request.session
    epoch = request.session.get(EPOCH_KEY)
    user = request.user
    if user.is_authenticated and type(epoch) is int and epoch == user.session_epoch:
        user._adc_http_session_epoch = epoch
        return False
    if was_authenticated or user.is_authenticated:
        logout(request)
        return True
    return False


def invalidate_contexts(user):
    from workspaces.models import WorkspaceContext

    WorkspaceContext.objects.filter(user=user).update(
        role='', clinic=None, patient_grant=None, medical_proxy=None,
        medical_proxy_revision=0, revision=F('revision') + 1, updated_at=timezone.now())


def revoke_sessions(user):
    """Caller already holds the account row lock for its authorized mutation."""
    if not connection.in_atomic_block:
        raise RuntimeError('Session revocation requires an account transaction')
    user.session_epoch = F('session_epoch') + 1
    user.save(update_fields=['session_epoch'])
    user.refresh_from_db(fields=['session_epoch'])
    invalidate_contexts(user)


def retain_current_session(request, user):
    previous = request.session.get(EPOCH_KEY)
    verified = type(previous) is int and request.session.get(MFA_EPOCH_KEY) == previous
    update_session_auth_hash(request, user)
    request.user = user
    user._adc_http_session_epoch = user.session_epoch
    request.session[EPOCH_KEY] = user.session_epoch
    if verified:
        request.session[MFA_EPOCH_KEY] = user.session_epoch

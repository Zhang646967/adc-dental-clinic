"""Shared server-side activation. Automatic activation happens only after login POST."""
from django.db import transaction
from django.core.exceptions import PermissionDenied
from django.middleware.csrf import rotate_token
from accounts.models import UserAccount
from accounts.sessions import EPOCH_KEY, LOGIN_CHANNEL_KEY
from workspaces.context import (SESSION_KEY, available_roles, channel_roles, ensure_context, attach, check_token)
from workspaces.models import WorkspaceContext
from workspaces.rules import CLINIC_ROLES, ROLES
from workspaces.selection import sole_role

EXPERIENCE_CLINIC_KEY = 'adc_experience_clinic'


def apply_role(request, ctx, role):
    """Caller must hold user/context locks; grant check never trusts a request role."""
    if role not in channel_roles(request.user,ctx):
        raise PermissionDenied('该身份已失效；请重新登录或核对授权。')
    ctx.role = role
    ctx.clinic = None
    ctx.patient_grant = None
    ctx.medical_proxy = None
    ctx.medical_proxy_revision = 0
    ctx.revision += 1
    ctx.save(update_fields=['role','clinic','patient_grant','medical_proxy','medical_proxy_revision','revision','updated_at'])
    request.session.pop('adc_guide', None)
    attach(request, ctx)
    return ROLES[role][1]


def apply_clinic(request, ctx, clinic_id):
    """Caller must hold locks for the account and workspace."""
    from registry.models import Clinic
    from workspaces.context import authorized_clinics, valid_context

    if ctx.role not in CLINIC_ROLES or not valid_context(request.user, ctx):
        raise PermissionDenied('当前工作身份不能选择门店。')
    try:
        clinic = authorized_clinics(request.user, ctx.role).get(pk=int(clinic_id))
    except (ValueError, TypeError, Clinic.DoesNotExist):
        raise PermissionDenied('没有目标诊所授权。') from None
    ctx.clinic = clinic
    ctx.revision += 1
    ctx.save(update_fields=['clinic', 'revision', 'updated_at'])
    attach(request, ctx)


def begin_login_workspace(request,channel='STAFF'):
    from accounts.mfa import gate

    phase = gate(request.user, request.session)
    if phase:
        request.session[LOGIN_CHANNEL_KEY] = channel
        return 'mfa_' + phase
    return complete_login_workspace(request, channel)


@transaction.atomic
def complete_login_workspace(request, channel='STAFF'):
    from accounts.mfa import gate

    if channel not in ('STAFF','PATIENT'):raise ValueError('Unknown login channel')
    current = UserAccount.objects.select_for_update().filter(pk=request.user.pk, is_active=True).first()
    if current is None or current.session_epoch != request.session.get(EPOCH_KEY):
        raise PermissionDenied('账号会话已失效，请重新登录。')
    phase = gate(current, request.session)
    if phase:
        request.session[LOGIN_CHANNEL_KEY] = channel
        return 'mfa_' + phase
    if request.session.pop(LOGIN_CHANNEL_KEY, None):
        request.session.cycle_key()
        rotate_token(request)
    # New authenticated session context; old browser sessions retain their own contexts.
    request.session.pop(SESSION_KEY, None)
    request.session.pop('adc_guide', None)
    request.session.pop('adc_booking_intent', None)
    ctx = ensure_context(request)
    ctx.login_channel=channel
    ctx.save(update_fields=['login_channel'])
    attach(request, ctx)
    role = sole_role(channel_roles(request.user,ctx))
    clinic = request.session.pop(EXPERIENCE_CLINIC_KEY, None)
    if role is None:
        return 'select_role'
    route = apply_role(request, ctx, role)
    if clinic and clinic['role'] == role and clinic['user'] == current.pk:
        from portal.course_roles import experience_roster
        if experience_roster().get(clinic['key'], {}).get('username') == current.username:
            try:
                apply_clinic(request, ctx, clinic['clinic'])
            except PermissionDenied:
                # A pending MFA session cannot keep a revoked clinic grant.
                pass
    return route


@transaction.atomic
def select_authorized_role(request, role, token):
    if not UserAccount.objects.select_for_update().filter(
            pk=request.user.pk, is_active=True, session_epoch=request.session.get(EPOCH_KEY)).exists():
        raise PermissionDenied('账号已停用或会话已失效，请重新登录。')
    ctx = WorkspaceContext.objects.select_for_update().get(pk=request.workspace.pk, user=request.user)
    if not check_token(ctx, token):
        raise PermissionDenied('身份选择页已过期，请刷新。')
    return apply_role(request, ctx, role)

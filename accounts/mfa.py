"""Account-scoped MFA. Acquire the user lock before touching any MFA row."""

import hmac
import secrets

from django.conf import settings
from django.contrib.auth.hashers import check_password
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from accounts import mfa_crypto as crypto
from accounts.models import MfaRecoveryCode, RoleAssignment, TotpCredential, UserAccount
from accounts.sessions import EPOCH_KEY, MFA_EPOCH_KEY
from adc_core.rules import RuleError
from care.audit import emit
from portal.course_roles import require_personal_password


ENROLLMENT_KEY = 'adc_mfa_enrollment'
HIGH_PRIVILEGE_ROLES = ('SYSADMIN', 'FINANCE', 'MANAGER', 'HQ')
MFA_LIMIT = 5
MFA_WINDOW_SECONDS = 300
ENROLLMENT_SECONDS = 600
RESET_SALT = 'adc.mfa.admin-reset.v1'


class MfaLimited(Exception):
    def __init__(self, retry_after):
        self.retry_after = retry_after
        super().__init__('身份核验次数过多，请稍后再试。')


def gate(user, session):
    if TotpCredential.objects.filter(user_id=user.pk, is_active=True).exists():
        return None if session.get(MFA_EPOCH_KEY) == user.session_epoch else 'verify'
    if settings.ADC_REQUIRE_HIGH_PRIVILEGE_MFA and RoleAssignment.objects.filter(
        user_id=user.pk, is_active=True, role__in=HIGH_PRIVILEGE_ROLES,
    ).filter(~Q(role='MANAGER') | Q(clinic__is_active=True)).exists():
        return 'enroll'
    return None


def _lock_self(user, session):
    if settings.ADC_READ_ONLY or not user.is_authenticated:
        raise PermissionDenied('当前不能办理账号安全操作。')
    fresh = UserAccount.objects.select_for_update().filter(pk=user.pk, is_active=True).first()
    if fresh is None or session.get(EPOCH_KEY) != fresh.session_epoch:
        raise PermissionDenied('登录状态已变化，请重新登录。')
    return fresh


def _credential(user, *, create=False):
    rows = TotpCredential.objects.select_for_update()
    if create:
        return rows.get_or_create(user=user)[0]
    return rows.get(user=user, is_active=True)


def _elapsed(credential, now):
    if credential.failure_window_started_at is None:
        return MFA_WINDOW_SECONDS
    return max(0, int((now - credential.failure_window_started_at).total_seconds()))


def _check_limit(credential, now):
    elapsed = _elapsed(credential, now)
    if elapsed < MFA_WINDOW_SECONDS and credential.failure_count >= MFA_LIMIT:
        raise MfaLimited(MFA_WINDOW_SECONDS - elapsed)


def _record_failure(credential, now):
    if _elapsed(credential, now) >= MFA_WINDOW_SECONDS:
        credential.failure_window_started_at = now
        credential.failure_count = 0
    credential.failure_count += 1
    credential.save(update_fields=['failure_count', 'failure_window_started_at'])


def _clear_failures(credential):
    credential.failure_window_started_at = None
    credential.failure_count = 0


@sensitive_variables()
def _replace_recovery_codes(credential):
    codes = set()
    while len(codes) < crypto.RECOVERY_GROUPS:
        codes.add(crypto.make_recovery_code())
    codes = sorted(codes)
    credential.recovery_codes.all().delete()
    MfaRecoveryCode.objects.bulk_create([
        MfaRecoveryCode(credential=credential, salted_hash=crypto.recovery_hash(code)) for code in codes
    ])
    return codes


@sensitive_variables()
def _check_factor(credential, code, now):
    if not isinstance(code, str) or len(code) > 40:
        return None
    code = code.strip()
    try:
        secret = crypto.decrypt_secret(credential.encrypted_secret, credential.user_id)
    except ValueError:
        # A damaged or inaccessible envelope must fail closed without exposing raw data.
        return None
    step = crypto.matching_step(secret, code, int(now.timestamp()) // crypto.TIME_STEP_SECONDS,
                                credential.last_used_step)
    if step is not None:
        credential.last_used_step = step
        return 'totp'
    for row in credential.recovery_codes.select_for_update().filter(used_at__isnull=True).order_by('pk'):
        supplied = crypto.recovery_hash(code, row.salted_hash.split('$', 1)[0])
        if supplied and hmac.compare_digest(row.salted_hash, supplied):
            row.used_at = now
            row.save(update_fields=['used_at'])
            return 'recovery'
    return None


@sensitive_variables()
def verify(user, session, password, code):
    with transaction.atomic():
        fresh = _lock_self(user, session)
        try:
            credential = _credential(fresh)
        except TotpCredential.DoesNotExist:
            raise PermissionDenied('当前没有可核验的动态口令。') from None
        now = timezone.now()
        _check_limit(credential, now)
        method = _check_factor(credential, code, now) if check_password(password, fresh.password) else None
        if method is None:
            _record_failure(credential, now)
            return False
        _clear_failures(credential)
        credential.save(update_fields=['last_used_step', 'failure_window_started_at', 'failure_count'])
        emit(fresh, 'MFA_LOGIN_VERIFIED', fresh, summary={'method': method})
    session[MFA_EPOCH_KEY] = fresh.session_epoch
    return True


@sensitive_variables()
def begin_enrollment(user, session, password):
    with transaction.atomic():
        fresh = _lock_self(user, session)
        require_personal_password(fresh)
        credential = _credential(fresh, create=True)
        if credential.is_active:
            raise PermissionDenied('账号已有动态口令。')
        now = timezone.now()
        _check_limit(credential, now)
        if not check_password(password, fresh.password):
            _record_failure(credential, now)
            return None
        secret = secrets.token_bytes(crypto.SECRET_BYTES)
        session[ENROLLMENT_KEY] = {
            'epoch': fresh.session_epoch,
            'expires': int(now.timestamp()) + ENROLLMENT_SECONDS,
            'encrypted': crypto.encrypt_secret(secret, fresh.pk),
        }
        emit(fresh, 'MFA_ENROLLMENT_STARTED', fresh)
    return crypto.manual_secret(secret)


@sensitive_variables()
def finish_enrollment(user, session, password, code):
    with transaction.atomic():
        fresh = _lock_self(user, session)
        require_personal_password(fresh)
        credential = _credential(fresh, create=True)
        if credential.is_active:
            raise PermissionDenied('账号已有动态口令。')
        now = timezone.now()
        _check_limit(credential, now)
        draft = session.get(ENROLLMENT_KEY, {})
        envelope = draft.get('encrypted')
        if not envelope or draft.get('epoch') != fresh.session_epoch or draft.get('expires', 0) <= now.timestamp():
            session.pop(ENROLLMENT_KEY, None)
            raise RuleError('绑定页面已过期，请重新开始。')
        try:
            secret = crypto.decrypt_secret(envelope, fresh.pk)
        except ValueError:
            session.pop(ENROLLMENT_KEY, None)
            raise RuleError('绑定页面已失效，请重新开始。') from None
        step = (crypto.matching_step(secret, code.strip(), int(now.timestamp()) // crypto.TIME_STEP_SECONDS)
                if check_password(password, fresh.password) else None)
        if step is None:
            _record_failure(credential, now)
            return None
        credential.encrypted_secret = envelope
        credential.is_active = True
        credential.last_used_step = step
        _clear_failures(credential)
        credential.save(update_fields=['encrypted_secret', 'is_active', 'last_used_step',
                                       'failure_window_started_at', 'failure_count'])
        codes = _replace_recovery_codes(credential)
        emit(fresh, 'MFA_ENROLLED', fresh, summary={'recovery_codes': len(codes)})
    session.pop(ENROLLMENT_KEY, None)
    session[MFA_EPOCH_KEY] = fresh.session_epoch
    return codes


@sensitive_variables()
def regenerate_recovery_codes(user, session, password, code):
    with transaction.atomic():
        fresh = _lock_self(user, session)
        if session.get(MFA_EPOCH_KEY) != fresh.session_epoch:
            raise PermissionDenied('请重新核验动态口令。')
        try:
            credential = _credential(fresh)
        except TotpCredential.DoesNotExist:
            raise PermissionDenied('请先绑定动态口令。') from None
        now = timezone.now()
        _check_limit(credential, now)
        method = _check_factor(credential, code, now) if check_password(password, fresh.password) else None
        if method is None:
            _record_failure(credential, now)
            return None
        _clear_failures(credential)
        credential.save(update_fields=['last_used_step', 'failure_window_started_at', 'failure_count'])
        codes = _replace_recovery_codes(credential)
        emit(fresh, 'MFA_RECOVERY_REGENERATED', fresh, summary={'recovery_codes': len(codes)})
    return codes


def _reset_state(actor, target):
    from accounts.governance import state_digest
    from care.models import AuditEvent

    workspace = getattr(actor, '_adc_workspace', None)
    if workspace is None:
        raise PermissionDenied('请先进入技术管理工作台。')
    mfa_cursor = AuditEvent.objects.filter(subject_type='useraccount', subject_key=str(target.pk),
        event_type__in=('MFA_ENROLLED', 'MFA_ADMIN_RESET', 'MFA_RECOVERY_REGENERATED'))
    return {'actor': actor.pk, 'target': target.pk, 'state': state_digest(target),
            'workspace': str(workspace.pk), 'revision': workspace.revision,
            'mfa_cursor': mfa_cursor.order_by('-pk').values_list('pk', flat=True).first()}


def reset_preview(actor, target):
    from accounts import governance

    governance.require_technical(actor)
    governance.protected_target(actor, target)
    if not TotpCredential.objects.filter(user=target, is_active=True).exists():
        raise RuleError('该账号目前没有已绑定的动态口令。')
    return signing.dumps(_reset_state(actor, target), salt=RESET_SALT)


@sensitive_variables()
@transaction.atomic
def admin_reset(actor, target_id, password, token, confirmed):
    from accounts import governance
    from accounts.sessions import revoke_sessions

    if confirmed is not True:
        raise RuleError('请明确确认重置。')
    target = governance.lock_operator(actor, password, target_id)
    if target is None:
        raise PermissionDenied('未找到可操作的账号。')
    governance.protected_target(actor, target)
    try:
        original = signing.loads(token, salt=RESET_SALT, max_age=900)
    except (signing.BadSignature, TypeError, ValueError):
        raise RuleError('重置页面已过期，请重新核对。') from None
    if original != _reset_state(actor, target):
        raise RuleError('账号或当前工作台已变化，请重新核对。')
    try:
        credential = _credential(target)
    except TotpCredential.DoesNotExist:
        raise RuleError('该账号目前没有已绑定的动态口令。') from None
    credential.recovery_codes.all().delete()
    credential.is_active = False
    credential.encrypted_secret = ''
    credential.last_used_step = None
    _clear_failures(credential)
    credential.save(update_fields=['is_active', 'encrypted_secret', 'last_used_step',
                                   'failure_window_started_at', 'failure_count'])
    revoke_sessions(target)
    emit(actor, 'MFA_ADMIN_RESET', target, summary={'sessions_revoked': True})

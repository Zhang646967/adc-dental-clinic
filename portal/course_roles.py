"""Isolated course roster, session entry and login-form prefill."""
import hashlib
import hmac
import json
import os
import re
from collections import OrderedDict
from pathlib import Path
from threading import Lock
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.hashers import check_password
from django.core.exceptions import PermissionDenied
from django.db import connection, transaction
from django.http import HttpResponseBadRequest, HttpResponseNotFound
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.functional import SimpleLazyObject
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_POST

from accounts.models import RoleAssignment, UserAccount
from accounts.password_limits import guard_password_login
from care.audit import emit
from portal.mini_api import endpoint, result
from portal.models import PatientAccess
from portal.policies import active_grants
from workspaces.activation import EXPERIENCE_CLINIC_KEY, begin_login_workspace
from workspaces.context import authorized_clinics, available_roles, existing_context
from workspaces.models import WorkspaceContext
from workspaces.rules import CLINIC_ROLES, ROLES


ROLE_OPTIONS = {
    'owner': ('patient', '患者本人', 'PATIENT'),
    'delegate': ('patient', '预约代办', 'PATIENT'),
    'medical': ('patient', '医疗代理', 'PATIENT'),
    'front': ('staff', '前台', 'FRONT_DESK'),
    'dentist': ('staff', '医师', 'DENTIST'),
    'nurse': ('staff', '护理', 'NURSE'),
    'pharmacist': ('staff', '药房', 'PHARMACIST'),
    'finance': ('staff', '财务', 'FINANCE'),
    'manager': ('staff', '门店主管', 'MANAGER'),
    'hq': ('staff', '总部管理', 'HQ'),
    'technical': ('staff', '技术管理员', 'SYSADMIN'),
    'manager_review': ('staff', '复核店长', 'MANAGER'),
    'finance_review': ('staff', '复核财务', 'FINANCE'),
}
EXPERIENCE_COPY = {
    'front': ('门店接诊', '前台接待', '核对预约、登记到诊，安排门店出诊。', '看排班时间轴和同名患者提示。'),
    'dentist': ('门店接诊', '接诊医师', '从接诊清单完成检查并核对治疗方案。', '打开 FDI 牙位图，查看诊椅旁的沟通视图。'),
    'pharmacist': ('门店接诊', '审方／发药药师', '审查处方，并核对调配及发药记录。', '从待审处方进入原单，再核对发药队列。'),
    'nurse': ('门店接诊', '临床护理', '按在诊流程核对和记录护理执行。', '从在诊队列打开护理执行记录。'),
    'manager': ('门店与连锁管理', '诊所店长', '安排门店运营并核对能力启停。', '查看待复核申请，核对变更前后的差异。'),
    'finance': ('门店与连锁管理', '连锁财务', '独立核对收退款、对账和日结。', '核对待复核收款项目及原始凭据。'),
    'hq': ('门店与连锁管理', '总部运营', '查阅连锁门店的授权汇总。', '比较各门店的运营数据。'),
    'technical': ('门店与连锁管理', '技术管理员', '维护员工账号与授权范围。', '核对独立账号、岗位和授权记录。'),
    'owner': ('患者服务', '患者端', '查看预约、就诊记录和本人获准查阅的报告。', '看首页下一次就诊主卡和未读报告提醒。'),
    'delegate': ('患者服务', '预约代办', '协助所选就诊人在获授权门店办理预约、改期与候补。',
                 '选定就诊人后，核对琥珀色代办横幅、授权门店预约及临床和费用信息的隔离。'),
    'medical': ('患者服务', '医疗代理', '在授权范围内查阅治疗方案和医疗告知，并提交代理意见。',
                '选定就诊人后，核对琥珀色代理横幅、指定方案进度及费用清单隔离。'),
    'manager_review': ('双人复核体验账号', '复核店长', '使用独立主管账号复核门店能力启停与运营审批。',
                       '对照同一待复核申请的版本、状态与四眼复核入口。'),
    'finance_review': ('双人复核体验账号', '复核财务', '使用独立财务账号复核收退款、预收抵扣与日结交接。',
                       '对照同一待核对日结单，核对发起人与复核人职责分离。'),
}
EXPERIENCE_KEYS = ('front', 'dentist', 'pharmacist', 'nurse', 'manager', 'finance', 'hq', 'technical',
                   'owner', 'delegate', 'medical', 'manager_review', 'finance_review')
REVIEW_KEYS = ('manager_review', 'finance_review')
ACTIVE_VIEW = ('system_entry', 'public_home')
INVITE_PATTERN = re.compile(r'[A-Za-z0-9_-]{43}')
PASSWORD_CACHE_SIZE = 64
_password_results = OrderedDict()
_password_lock = Lock()


def _synthetic_database():
    return (settings.ADC_CLINICAL_SYNTHETIC and not settings.ADC_CLINIC_INSTALLATION
            and connection.settings_dict['NAME'] != 'adc_clinic')


@sensitive_variables()
def current_roster(filename, *, private=False):
    if not _synthetic_database() or not filename:
        return {}
    try:
        path = Path(filename)
        with path.open('rb') as file:
            if private and os.fstat(file.fileno()).st_mode & 0o077:
                return {}
            contents = file.read(16385)
        if len(contents) > 16384:
            return {}
        value = json.loads(contents)
        expiry = parse_datetime(value['expires_at'])
        if expiry is None or not timezone.is_aware(expiry) or expiry <= timezone.now():
            return {}
        return value if isinstance(value.get('roles'), dict) else {}
    except (OSError, ValueError, TypeError, KeyError):
        return {}


@sensitive_variables()
def invitation(raw):
    if not INVITE_PATTERN.fullmatch(raw):
        return {}
    roster = current_roster(settings.ADC_COURSE_ROLE_FILE)
    digest = hashlib.sha256(raw.encode()).hexdigest()
    expected = roster.get('invite_sha256')
    if isinstance(expected, str) and re.fullmatch('[a-f0-9]{64}', expected) and hmac.compare_digest(expected, digest):
        return roster['roles']
    return {}


@sensitive_variables()
def public_trial_roles():
    if not public_trial_database():
        return {}
    roster = current_roster(settings.ADC_PUBLIC_TRIAL_ROLE_FILE)
    if (roster.get('purpose') != 'public-role-trial-v1' or 'invite_sha256' in roster
            or roster.get('database') != connection.settings_dict['NAME']):
        return {}
    return {
        role: entry for role, entry in roster['roles'].items()
        if role in ROLE_OPTIONS and role != 'technical' and ROLE_OPTIONS[role][2] != 'SYSADMIN'
        and isinstance(entry, dict) and isinstance(entry.get('username'), str)
        and re.fullmatch(r'trial_' + role + r'(?:_[a-zA-Z0-9_-]+)?', entry['username'])
    }


def public_trial_database():
    return (_synthetic_database() and settings.ADC_PUBLIC_TRIAL_ROLE_FILE
            and re.fullmatch(r'adc_public_trial_[a-z0-9_]+', connection.settings_dict['NAME'] or ''))


@sensitive_variables()
def experience_roster():
    """Legacy private invitations never turn into a public role selector."""
    public = public_trial_roles()
    if public:
        return public
    if not _synthetic_database() or connection.settings_dict['NAME'] != 'adc_rc_demo':
        return {}
    roster = current_roster(settings.ADC_COURSE_ROLE_FILE, private=True)
    if (roster.get('database') == 'adc_rc_demo' and roster.get('purpose') == 'course-role-experience-v1'
            and 'invite_sha256' not in roster):
        return {key: value for key, value in roster['roles'].items() if key in ROLE_OPTIONS}
    return {}


def require_personal_password(user):
    if public_trial_database() and any(
        re.fullmatch(r'trial_' + role + r'(?:_[a-zA-Z0-9_-]+)?', user.username) for role in ROLE_OPTIONS
    ):
        raise PermissionDenied('此岗位使用共用体验账号，密码由门店统一维护。')
    if connection.settings_dict['NAME'] == 'adc_rc_demo' and any(
        isinstance(row, dict) and row.get('username') == user.username for row in experience_roster().values()
    ):
        raise PermissionDenied('此岗位使用共用体验账号，密码由门店统一维护。')


def _shared_experience_password(user):
    try:
        require_personal_password(user)
    except PermissionDenied:
        return True
    return False


def assigned_to(role, user):
    if set(available_roles(user)) != {ROLE_OPTIONS[role][2]}:
        return False
    if role == 'owner':
        return PatientAccess.objects.filter(user=user, is_active=True, patient__is_active=True).exists()
    if role == 'delegate':
        return active_grants(user).exists()
    if role == 'medical':
        from portal.medical_authority import active_proxies
        return active_proxies(user).exists()
    return True


@sensitive_variables()
def _password_matches(user, password):
    encoded = user.password
    candidate_digest = hashlib.sha256(password.encode()).hexdigest()
    key = (user.pk, encoded, candidate_digest)
    # Single flight per process. Role, activity and roster checks always run again.
    with _password_lock:
        if key not in _password_results:
            _password_results[key] = check_password(password, encoded)
            if len(_password_results) > PASSWORD_CACHE_SIZE:
                _password_results.popitem(last=False)
        _password_results.move_to_end(key)
        return _password_results[key]


@sensitive_variables()
def eligible_account(role, entry):
    if not isinstance(entry, dict) or role not in ROLE_OPTIONS:
        return None
    if public_trial_database() and (role == 'technical' or ROLE_OPTIONS[role][2] == 'SYSADMIN'):
        return None
    username, password = entry.get('username'), entry.get('password')
    if not isinstance(username, str) or not 0 < len(username) <= 150:
        return None
    if not isinstance(password, str) or not 0 < len(password) <= 128:
        return None
    user = UserAccount.objects.filter(username=username, is_active=True, is_staff=False, is_superuser=False).first()
    if user is None:
        return None
    if public_trial_database() and RoleAssignment.objects.filter(user=user, role='SYSADMIN', is_active=True).exists():
        return None
    if user.has_usable_password() and assigned_to(role, user):
        return user
    return None


@sensitive_variables()
def permitted_entry(role, entry, *, verify_password=False):
    user = eligible_account(role, entry)
    return user is not None and (not verify_password or _password_matches(user, entry['password']))


def _experience_clinic(user, role, entry):
    configured = entry.get('clinic_id')
    if role not in CLINIC_ROLES:
        return None
    clinics = authorized_clinics(user, role)
    if configured is not None:
        return clinics.filter(pk=configured).first() if type(configured) is int and configured > 0 else None
    options = list(clinics[:2])
    return options[0] if len(options) == 1 else None


@sensitive_variables()
def _entry_for(roster, key):
    entry = roster.get(key)
    if not isinstance(entry, dict) or key not in ROLE_OPTIONS:
        return None
    if key in REVIEW_KEYS:
        principal = roster.get(key.removesuffix('_review'))
        if not isinstance(principal, dict) or principal.get('username') == entry.get('username'):
            return None
    return entry


@sensitive_variables()
def _experience_cards(request):
    roster = experience_roster()
    if not roster:
        return []
    active = existing_context(request) if request.user.is_authenticated else None
    cards = []
    for key in EXPERIENCE_KEYS:
        entry = _entry_for(roster, key)
        user = eligible_account(key, entry)
        if user is None or not _password_matches(user, entry['password']):
            continue
        channel, _, role = ROLE_OPTIONS[key]
        group, label, purpose, highlight = EXPERIENCE_COPY[key]
        clinic = _experience_clinic(user, role, entry)
        if role in CLINIC_ROLES and clinic is None:
            continue
        review = key in REVIEW_KEYS
        scope = clinic.name if clinic else (
            '本人接诊范围' if role == 'DENTIST' else '所选就诊人与授权范围' if role == 'PATIENT'
            else '账号与技术授权' if role == 'SYSADMIN' else '连锁授权范围'
        )
        address = reverse('portal_login' if channel == 'patient' else 'login')
        cards.append(dict(key=key, label=label, role=role, group=group, scope=scope, purpose=purpose,
                          highlight=highlight, review=review,
                          current=bool(active and active.role == role and active.user_id == user.pk),
                          login_url=address + '?' + urlencode({'course_role': key})))
    return cards


def experience_context(request):
    if not _synthetic_database() or not (settings.ADC_COURSE_ROLE_FILE or settings.ADC_PUBLIC_TRIAL_ROLE_FILE):
        return {}
    match = getattr(request, 'resolver_match', None)
    if not request.user.is_authenticated and (match is None or match.url_name not in ACTIVE_VIEW):
        return {}
    result = {'experience_roles': SimpleLazyObject(lambda: _experience_cards(request))}
    if request.user.is_authenticated:
        result['shared_experience_password'] = SimpleLazyObject(lambda: _shared_experience_password(request.user))
    return result


@sensitive_variables()
def picker_context(request, channel):
    roster = experience_roster()
    if roster:
        key = request.GET.get('course_role', '')
        option = ROLE_OPTIONS.get(key)
        selected = key if (request.method == 'GET' and option and option[0] == channel and
                           permitted_entry(key, _entry_for(roster, key), verify_password=True)) else ''
        if selected or any(target == channel and permitted_entry(
                role, _entry_for(roster, role), verify_password=True)
                for role, (target, _, _) in ROLE_OPTIONS.items()):
            return {'course_role_picker': True, 'public_role_trial': True, 'course_role_choice': selected}
    legacy = current_roster(settings.ADC_COURSE_ROLE_FILE).get('invite_sha256')
    return {'course_role_picker': isinstance(legacy, str) and bool(re.fullmatch('[a-f0-9]{64}', legacy))}


@transaction.atomic
def _exit_experience_session(request):
    active = existing_context(request) if request.user.is_authenticated else None
    if active:
        from django.db.models import F
        UserAccount.objects.select_for_update().filter(pk=request.user.pk).exists()
        WorkspaceContext.objects.filter(pk=active.pk, user=request.user).update(
            role='', clinic=None, patient_grant=None, medical_proxy=None, medical_proxy_revision=0,
            revision=F('revision') + 1, updated_at=timezone.now(),
        )
    logout(request)
    request.workspace = None


@never_cache
@require_POST
@csrf_protect
@sensitive_post_parameters()
@sensitive_variables()
def enter_experience(request):
    roster = experience_roster()
    if not roster:
        return HttpResponseNotFound()
    if (set(request.POST) - {'role_key', 'csrfmiddlewaretoken'}
            or len(request.POST.getlist('role_key')) != 1):
        return HttpResponseBadRequest()
    key = request.POST['role_key']
    entry = _entry_for(roster, key)
    candidate = eligible_account(key, entry)
    if candidate is None:
        return HttpResponseNotFound()
    channel, _, role = ROLE_OPTIONS[key]
    clinic = _experience_clinic(candidate, role, entry)
    if role in CLINIC_ROLES and clinic is None:
        return HttpResponseNotFound()
    _exit_experience_session(request)

    @sensitive_variables()
    def connect(request):
        authenticated = authenticate(request, username=entry['username'], password=entry['password'])
        if authenticated is None:
            return HttpResponseNotFound()
        current = UserAccount.objects.select_for_update().filter(
            pk=authenticated.pk, is_active=True, is_superuser=False, is_staff=False).first()
        if (current is None or current.pk != candidate.pk or current.password != authenticated.password
                or current.session_epoch != authenticated.session_epoch or not assigned_to(key, current)):
            return HttpResponseNotFound()
        target_clinic = _experience_clinic(current, role, entry)
        if role in CLINIC_ROLES and (target_clinic is None or target_clinic.pk != clinic.pk):
            return HttpResponseNotFound()
        login(request, current, backend=authenticated.backend)
        if target_clinic:
            request.session[EXPERIENCE_CLINIC_KEY] = dict(key=key, user=current.pk, role=role, clinic=target_clinic.pk)
        try:
            route = begin_login_workspace(request, channel=channel.upper())
        except PermissionDenied:
            _exit_experience_session(request)
            return HttpResponseNotFound()
        if route not in (ROLES[role][1], 'mfa_enroll', 'mfa_verify'):
            _exit_experience_session(request)
            return HttpResponseNotFound()
        emit(current, 'COURSE_EXPERIENCE_LOGIN', current, summary={'role': role, 'mfa_pending': route.startswith('mfa_')})
        return redirect(route)

    return guard_password_login(request, connect, route='course_experience_login',
                                credentials=(entry['username'], entry['password']))


@sensitive_post_parameters('invite')
@endpoint(('POST',), public=True)
@sensitive_variables()
def prefill(request, channel):
    unavailable = {'status': 404, 'code': 'COURSE_UNAVAILABLE',
                   'message': '体验入口无效或已过期。你可以继续手动登录。'}
    public = request.POST.get('trial') == 'public' and 'invite' not in request.POST
    if public:
        roles = experience_roster()
    else:
        roles = invitation(request.POST.get('invite', ''))
    role = request.POST.get('role', '')
    if role:
        option = ROLE_OPTIONS.get(role)
        entry = _entry_for(roles, role) if public else roles.get(role)
        if option is None or option[0] != channel or not permitted_entry(role, entry, verify_password=public):
            return result(request, **unavailable)
        return result(request, {'username': entry['username'], 'password': entry['password']})
    choices = [
        {'id': key, 'label': label} for key, (target, label, _) in ROLE_OPTIONS.items()
        if target == channel and permitted_entry(
            key, _entry_for(roles, key) if public else roles.get(key), verify_password=public)
    ]
    if not choices:
        return result(request, **unavailable)
    return result(request, {'roles': choices})

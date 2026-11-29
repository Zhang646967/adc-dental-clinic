from django.conf import settings
from django.core.exceptions import PermissionDenied
from accounts.finance_access import lock_finance_write
from accounts.models import RoleAssignment
from accounts.policies import bindings, lock_clinic_grant, require_writable
from adc_core.proposals import workspace_binding
from registry.module_activation import any_clinic_module_enabled, module_enabled, module_enabled_clinic_ids
from registry.models import ClinicModuleActivation

ROLES = ('FRONT_DESK', 'MANAGER', 'FINANCE', 'HQ')
MODULE = 'INSURANCE_ESTIMATION'


def estimation_enabled(clinic_id=None):
    if clinic_id is None:
        return any_clinic_module_enabled(MODULE)
    return module_enabled(clinic_id, MODULE)


def operational_rows(rows, clinic_lookup):
    if settings.ADC_CLINICAL_SYNTHETIC:
        unavailable = ClinicModuleActivation.objects.filter(module_code=MODULE,
            operating_mode__in=('DISABLED', 'PRODUCTION')).values('clinic_id')
        return rows.exclude(**{clinic_lookup + '__in': unavailable})
    return rows.filter(**{clinic_lookup + '__in': module_enabled_clinic_ids(MODULE)})


def scope(actor, roles=ROLES, *, lock=False, simulation=False):
    b = workspace_binding(actor, roles)
    if simulation and not settings.ADC_CLINICAL_SYNTHETIC:
        raise PermissionDenied('当前仅开放院内医保测算，不执行模拟结算。')
    if not estimation_enabled(b['clinic']):
        raise PermissionDenied('当前未开通院内医保测算。')
    if lock:
        require_writable(actor)
    if b['role'] in ('FRONT_DESK', 'MANAGER'):
        if lock:
            lock_clinic_grant(actor, b['clinic'], (b['role'],))
        elif not bindings(actor).filter(role=b['role'], scope_kind='CLINIC', clinic_id=b['clinic']).exists():
            raise PermissionDenied('请先选择获授权的本店工作区。')
    elif b['role'] in ('FINANCE', 'HQ'):
        if lock:
            lock_finance_write(actor)
        elif not bindings(actor).filter(role=b['role'], scope_kind='CHAIN').exists():
            raise PermissionDenied('需要当前全链财务或总部汇总授权。')
    return b


def preparer_active(user_id, role, clinic_id=None):
    q = RoleAssignment.objects.filter(user_id=user_id, user__is_active=True, is_active=True, role=role)
    return q.filter(scope_kind='CHAIN' if role == 'FINANCE' else 'CLINIC', clinic_id=clinic_id).exists()

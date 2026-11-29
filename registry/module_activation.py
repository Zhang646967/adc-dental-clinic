"""One clinic's capability admission and independently reviewed changes."""
import hashlib
import json
from uuid import UUID

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from accounts.models import RoleAssignment, UserAccount
from accounts.policies import lock_clinic_grant
from adc_core.commands import business_errors
from adc_core.proposals import proposal, read_proposal, workspace_binding
from adc_core.rules import RuleError
from care.audit import emit
from registry.models import Clinic, ClinicModuleActivation, ClinicModuleActivationRequest
from registry.module_activation_models import ModuleCode, OperatingMode, ReviewState


ROLES = ('MANAGER',)
REQUEST_CONTRACT = 'adc.clinic.module.request.v1'
REVIEW_CONTRACT = 'adc.clinic.module.review.v1'
DECISIONS = {'approve': ReviewState.APPROVED, 'reject': ReviewState.REJECTED}


def legacy_module_enabled(module_code):
    if not settings.ADC_CLINICAL_SYNTHETIC:
        return False
    return {
        ModuleCode.PRESCRIPTION: settings.ADC_PRESCRIPTION_REHEARSAL,
        ModuleCode.DISPENSING: settings.ADC_PRESCRIPTION_REHEARSAL and settings.ADC_DISPENSING_REHEARSAL,
        ModuleCode.SUPPLIES_NURSING: settings.ADC_STOCK_REHEARSAL,
        ModuleCode.INSURANCE_ESTIMATION: True,
    }.get(module_code, False)


def _production_clinic_ids(module_code):
    return ClinicModuleActivation.objects.filter(
        module_code=module_code, operating_mode=OperatingMode.PRODUCTION,
    ).values('clinic_id')


def _blocked_rehearsal_clinic_ids(module_code):
    return ClinicModuleActivation.objects.filter(module_code=module_code).exclude(
        operating_mode=OperatingMode.REHEARSAL,
    ).values('clinic_id')


def module_enabled_clinic_ids(module_code):
    clinics = Clinic.objects.filter(is_active=True)
    if module_code not in ModuleCode.values:
        return clinics.none().values('pk')
    if settings.ADC_CLINICAL_SYNTHETIC:
        # A clinic without a record retains legacy rehearsal behavior. An explicit
        # stop or formal activation takes precedence over a global rehearsal flag.
        if not legacy_module_enabled(module_code):
            return clinics.none().values('pk')
        clinics = clinics.exclude(pk__in=_blocked_rehearsal_clinic_ids(module_code))
        if module_code == ModuleCode.DISPENSING:
            clinics = clinics.exclude(pk__in=_blocked_rehearsal_clinic_ids(ModuleCode.PRESCRIPTION))
    else:
        clinics = clinics.filter(pk__in=_production_clinic_ids(module_code))
        if module_code == ModuleCode.DISPENSING:
            clinics = clinics.filter(pk__in=_production_clinic_ids(ModuleCode.PRESCRIPTION))
    return clinics.order_by().values('pk')


def module_enabled(clinic_id, module_code):
    return clinic_id is not None and module_enabled_clinic_ids(module_code).filter(pk=clinic_id).exists()


def any_clinic_module_enabled(module_code):
    return module_enabled_clinic_ids(module_code).exists()


def has_production_approval(clinic_id, module_code):
    """Retained decision history, independent of the current admission state."""
    return ClinicModuleActivationRequest.objects.filter(
        clinic_id=clinic_id, module_code=module_code, operating_mode=OperatingMode.PRODUCTION,
        state=ReviewState.APPROVED,
    ).exists()


def rehearsal_seed_allowed(clinic_id, module_code, *, lock=False):
    """Use lock=True just before seeding, after acquiring account/authority locks."""
    if not legacy_module_enabled(module_code):
        return False
    clinics = Clinic.objects.filter(pk=clinic_id, is_active=True)
    if lock:
        clinics = clinics.select_for_update()
    return clinics.exists() and module_enabled(clinic_id, module_code)


def manager_clinic(actor):
    clinic_id = workspace_binding(actor, ROLES)['clinic']
    if not Clinic.objects.filter(pk=clinic_id, is_active=True).exists():
        raise PermissionDenied('请选择当前有效的门店工作区。')
    return clinic_id


def _modes(clinic_id, *, lock=False):
    rows = ClinicModuleActivation.objects.filter(clinic_id=clinic_id).order_by('module_code')
    if lock:
        rows = rows.select_for_update()
    return {row.module_code: row for row in rows}


def _mode(modes, module_code):
    row = modes.get(module_code)
    return (row.operating_mode, row.operating_revision) if row else (OperatingMode.DISABLED, 0)


def _latest_request(clinic_id, module_code):
    return ClinicModuleActivationRequest.objects.filter(clinic_id=clinic_id, module_code=module_code).order_by('-pk').first()


def _state_digest(modes, module_code, request):
    related = (ModuleCode.DISPENSING, ModuleCode.PRESCRIPTION) if module_code in (
        ModuleCode.DISPENSING, ModuleCode.PRESCRIPTION) else (module_code,)
    cursor = [request.pk, request.state] if request else None
    raw = json.dumps([[(code, _mode(modes, code)) for code in related], cursor], separators=(',', ':'))
    return hashlib.sha256(raw.encode()).hexdigest()


def _request_fields(module_code, operating_mode, reason):
    if module_code not in ModuleCode.values or operating_mode not in OperatingMode.values:
        raise RuleError('请选择有效的门店能力与目标状态。')
    if operating_mode == OperatingMode.PRODUCTION and settings.ADC_CLINICAL_SYNTHETIC:
        raise RuleError('当前实例处于合成演练环境，不能申请正式启用。')
    if not isinstance(reason, str) or not 4 <= len(reason.strip()) <= 500:
        raise RuleError('请填写 4 至 500 字的操作依据。')
    return reason.strip()


def _request_available(mode, next_mode, latest):
    if latest and latest.state == ReviewState.PENDING:
        raise RuleError('该能力已有待复核申请，请先处理原申请。')
    if mode == next_mode:
        raise RuleError('目标状态与当前生效状态相同。')


def _dependency(modes, module_code, operating_mode):
    if module_code == ModuleCode.DISPENSING and operating_mode == OperatingMode.PRODUCTION:
        if _mode(modes, ModuleCode.PRESCRIPTION)[0] != OperatingMode.PRODUCTION:
            raise RuleError('正式启用调配与发药前，请先正式启用本店开方与审方。')
    if module_code == ModuleCode.PRESCRIPTION and operating_mode != OperatingMode.PRODUCTION:
        if _mode(modes, ModuleCode.DISPENSING)[0] == OperatingMode.PRODUCTION:
            raise RuleError('本店调配与发药仍正式启用，请先办理该能力的停用。')


@sensitive_variables()
def prepare_activation_request(*, actor, module_code, operating_mode, reason):
    clinic_id = manager_clinic(actor)
    reason = _request_fields(module_code, operating_mode, reason)
    modes = _modes(clinic_id)
    mode, revision = _mode(modes, module_code)
    latest = _latest_request(clinic_id, module_code)
    _request_available(mode, operating_mode, latest)
    data = {'clinic': clinic_id, 'module_code': module_code, 'operating_mode': operating_mode, 'reason': reason,
            'state_digest': _state_digest(modes, module_code, latest)}
    return dict(data, current_mode=mode, current_revision=revision,
                proposal_token=proposal(actor, REQUEST_CONTRACT, ROLES, data))


@sensitive_variables()
def _lock_scope(actor, clinic_id, operator_password, *, requester_id=None, require_requester=False):
    if settings.ADC_READ_ONLY:
        raise PermissionDenied('当前实例仅可查看门店能力。')
    if manager_clinic(actor) != clinic_id:
        raise PermissionDenied('当前工作区不能办理该门店的申请。')
    ids = sorted({actor.pk, requester_id} - {None})
    people = {person.pk: person for person in UserAccount.objects.select_for_update().filter(pk__in=ids).order_by('pk')}
    lock_clinic_grant(actor, clinic_id, ROLES)
    if not people[actor.pk].check_password(operator_password):
        raise RuleError('密码核对失败，本次未执行。')
    if require_requester and (not people[requester_id].is_active or not RoleAssignment.objects.select_for_update().filter(
            user_id=requester_id, clinic_id=clinic_id, role='MANAGER', scope_kind='CLINIC', is_active=True).exists()):
        raise RuleError('申请人的本店授权已失效，请驳回该申请后重新提交。')
    if not Clinic.objects.select_for_update().filter(pk=clinic_id, is_active=True).exists():
        raise PermissionDenied('当前门店已停用。')
    # The clinic root serializes inserts for the initially absent module rows.
    return _modes(clinic_id, lock=True)


@business_errors
@transaction.atomic
@sensitive_variables()
def confirm_activation_request(*, actor, proposal_token, operator_password, confirmed):
    if confirmed is not True:
        raise RuleError('请明确确认本次门店能力申请。')
    payload = read_proposal(actor, REQUEST_CONTRACT, ROLES, proposal_token)
    data = payload['data']
    clinic_id, code, target = data['clinic'], data['module_code'], data['operating_mode']
    modes = _lock_scope(actor, clinic_id, operator_password)
    old_request = ClinicModuleActivationRequest.objects.filter(clinic_id=clinic_id,
        requested_by=actor, operation_id=payload['operation']).first()
    if old_request:
        return old_request, True
    reason = _request_fields(code, target, data['reason'])
    latest = _latest_request(clinic_id, code)
    if data['state_digest'] != _state_digest(modes, code, latest):
        raise RuleError('门店能力或申请已变化，请重新预览。')
    mode, revision = _mode(modes, code)
    _request_available(mode, target, latest)
    row = ClinicModuleActivationRequest.objects.create(clinic_id=clinic_id, module_code=code, operating_mode=target,
        based_on_revision=revision, requested_by=actor, reason=reason, operation_id=payload['operation'])
    emit(actor, 'CLINIC_MODULE_REQUESTED', row, summary={'module': code, 'mode': target, 'revision': revision})
    return row, False


def _own_request(clinic_id, request_id, *, lock=False):
    rows = ClinicModuleActivationRequest.objects.filter(clinic_id=clinic_id, pk=request_id)
    if lock:
        rows = rows.select_for_update()
    row = rows.first()
    if row is None:
        raise Http404('未找到本门店的能力申请。')
    return row


def _decision(row, actor, decision):
    if row.requested_by_id == actor.pk:
        raise PermissionDenied('申请人与复核人必须为不同账号。')
    if decision not in DECISIONS:
        raise RuleError('请选择通过或驳回。')
    return DECISIONS[decision]


@sensitive_variables()
def prepare_activation_review(*, actor, request_id, decision):
    clinic_id = manager_clinic(actor)
    row = _own_request(clinic_id, request_id)
    _decision(row, actor, decision)
    if row.state != ReviewState.PENDING:
        raise RuleError('该申请已经办结，请核对留存记录。')
    modes = _modes(clinic_id)
    mode, revision = _mode(modes, row.module_code)
    data = {'clinic': clinic_id, 'request_id': row.pk, 'decision': decision,
            'state_digest': _state_digest(modes, row.module_code, row)}
    return dict(data, module_code=row.module_code, operating_mode=row.operating_mode,
                current_mode=mode, current_revision=revision,
                proposal_token=proposal(actor, REVIEW_CONTRACT, ROLES, data))


@business_errors
@transaction.atomic
@sensitive_variables()
def confirm_activation_review(*, actor, proposal_token, operator_password, confirmed, request_id=None):
    if confirmed is not True:
        raise RuleError('请明确确认本次独立复核。')
    payload = read_proposal(actor, REVIEW_CONTRACT, ROLES, proposal_token)
    data = payload['data']
    clinic_id = manager_clinic(actor)
    if clinic_id != data['clinic'] or (request_id is not None and request_id != data['request_id']):
        raise PermissionDenied('确认内容与当前门店的复核来源不同。')
    preview = _own_request(clinic_id, data['request_id'])
    target = _decision(preview, actor, data['decision'])
    modes = _lock_scope(actor, clinic_id, operator_password, requester_id=preview.requested_by_id,
                        require_requester=target == ReviewState.APPROVED and preview.state == ReviewState.PENDING)
    row = _own_request(clinic_id, data['request_id'], lock=True)
    if row.state != ReviewState.PENDING:
        if (row.state == target and row.reviewed_by_id == actor.pk
                and row.review_operation_id == UUID(payload['operation'])):
            return row, True
        raise RuleError('该申请已经办结，请核对留存记录。')
    code = row.module_code
    mode, revision = _mode(modes, code)
    if data['state_digest'] != _state_digest(modes, code, row):
        raise RuleError('门店能力已变化，请重新预览。')
    if target == ReviewState.APPROVED:
        if row.based_on_revision != revision or row.operating_mode == mode:
            raise RuleError('申请所依据的生效版本已变化，请驳回后重新申请。')
        _request_fields(code, row.operating_mode, row.reason)
        _dependency(modes, code, row.operating_mode)
    row.state, row.reviewed_by, row.reviewed_at = target, actor, timezone.now()
    row.review_operation_id = payload['operation']
    row.save(update_fields=['state', 'reviewed_by', 'reviewed_at', 'review_operation_id'])
    if target == ReviewState.APPROVED:
        revision += 1
        activation = modes.get(code) or ClinicModuleActivation(clinic_id=clinic_id, module_code=code)
        activation.operating_mode, activation.operating_revision = row.operating_mode, revision
        activation.requested_by_id, activation.reviewed_by = row.requested_by_id, actor
        activation.reason, activation.operation_id = row.reason, row.operation_id
        activation.save()
    emit(actor, 'CLINIC_MODULE_REVIEWED', row, summary={'module': code, 'mode': row.operating_mode,
                                                     'state': target, 'revision': revision})
    return row, False

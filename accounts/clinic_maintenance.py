"""Signed, clinic-bound commands for retained operational master data."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Max
from django.http import Http404
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from accounts.models import RoleAssignment, UserAccount
from accounts.policies import lock_clinic_grant
from adc_core.commands import business_errors
from adc_core.proposals import proposal, read_proposal
from adc_core.rules import RuleError
from care.audit import emit
from care.models import AuditEvent
from clinical.authority_services import date_time, lock_people
from clinical.examination_models import ExaminationDuty, ExaminationProject
from clinical.examination_setup import change_site_project_mode
from clinical.models import ClinicalReviewerAppointment, ProfessionalAuthorization
from clinical.prescription_models import PrescriptionCatalogueItem, PrescriptionDuty
from registry.models import Clinic
from registry.module_activation import manager_clinic
from scheduling.resource_models import BookingService
from supplies.models import NursingDuty, StockItem, StockItemAvailability

ROLES = ('MANAGER',)
CONTRACT = 'adc.clinic-maintenance.v1'
DUTIES = {
    'PRESCRIBE': ('处方开具', 'DENTIST', PrescriptionDuty),
    'REVIEW': ('处方审核', 'PHARMACIST', PrescriptionDuty),
    'DISPENSE': ('调配与发药', 'PHARMACIST', PrescriptionDuty),
    'EXECUTE': ('护理执行', 'NURSE', NursingDuty),
    'STERILITY': ('无菌放行', 'NURSE', NursingDuty),
    'EXAM_REVIEW': ('检查报告审核', 'DENTIST', ExaminationDuty),
}
RESERVED = re.compile(r'(^|[-_])(SIM|SYNTHETIC|REHEARSAL|DEMO|TEST|MOCK)(?:[-_]|$)', re.I)
RESERVED_NAMES = ('演练专用', '模拟样品', '测试专用', '课程合成')


@dataclass
class Change:
    values: dict
    state: list
    display: list
    target: object = None

    def payload(self, page, action, clinic_id):
        raw = json.dumps(self.state, default=str, separators=(',', ':'))
        return dict(page=page, action=action, clinic=clinic_id, values=self.values,
                    state_digest=hashlib.sha256(raw.encode()).hexdigest())


def _find(rows, lock):
    if lock:
        rows = rows.select_for_update(of=('self',))
    row = rows.first()
    if row is None:
        raise Http404('该记录不属于当前门店或已不可办理。')
    return row


def _cursor(row):
    return AuditEvent.objects.filter(subject_type=row._meta.model_name, subject_key=str(row.pk)).aggregate(
        cursor=Max('pk'))['cursor'] or 0


def _text(value, size):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= size:
        raise RuleError('请填写有效的目录文字和规格。')
    value = value.strip()
    if any(marker in value for marker in RESERVED_NAMES):
        raise RuleError('请核对正式目录的原始凭据。')
    return value


def _code(value, size=30):
    value = _text(value, size)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:/-]*', value) or RESERVED.search(value):
        raise RuleError('请使用原始目录或专业职责凭据中的正式编号。')
    return value


def _price(value):
    try:
        amount = Decimal(value)
        if not amount.is_finite() or not 0 < amount <= Decimal('99999999.99') or amount != amount.quantize(Decimal('.01')):
            raise ValueError
    except (InvalidOperation, TypeError, ValueError):
        raise RuleError('请填写大于零且保留两位小数以内的本店计价。') from None
    return str(amount.quantize(Decimal('.01')))


def _project(clinic, project_id, lock, *, allow_suspended=True):
    modes = [ExaminationProject.Mode.SITE]
    if allow_suspended:
        modes.append(ExaminationProject.Mode.SUSPENDED)
    rows = ExaminationProject.objects.select_related('service__department').filter(
        pk=project_id, is_active=True, operating_mode__in=modes, service__department__clinic_id=clinic.pk)
    if lock:
        # Match the site setup command: service before project and duties.
        service_id = _find(rows, False).service_id
        _find(BookingService.objects.filter(pk=service_id, department__clinic=clinic), True)
        rows = rows.filter(service_id=service_id)
    return _find(rows, lock)


def _effective_service(project):
    if not project.service.is_active or not project.service.department.is_active:
        raise RuleError('预约服务或所属科室已暂停。')


def examination_change(actor, clinic, action, fields, lock):
    if action not in ('ENABLE', 'DISABLE'):
        raise RuleError('请选择启用或暂停。')
    if settings.ADC_CLINICAL_SYNTHETIC:
        raise PermissionDenied('检查项目启停仅用于本店正式配置。')
    row = _project(clinic, fields.get('project'), lock)
    if action == 'ENABLE':
        _effective_service(row)
    target = ExaminationProject.Mode.SITE if action == 'ENABLE' else ExaminationProject.Mode.SUSPENDED
    if row.operating_mode == target:
        raise RuleError('项目已处于所选状态，请核对当前结果。')
    return Change(dict(project=row.pk), [row.pk, row.operating_revision, row.operating_mode, _cursor(row)],
                  [('项目', row.name), ('原状态', row.get_operating_mode_display()),
                   ('办理后', target.label)], row)


def _new_catalogue(action, clinic, fields):
    values = dict(code=_code(fields.get('code')), name=_text(fields.get('name'), 100),
                  unit=_text(fields.get('unit'), 16))
    model = PrescriptionCatalogueItem if action == 'ADD_DRUG' else StockItem
    if model.objects.filter(clinic=clinic, code=values['code']).exists():
        raise RuleError('本店已使用该目录编号，请核对现有品项。')
    if action == 'ADD_DRUG':
        if StockItem.objects.filter(clinic=clinic, code=values['code']).exists():
            raise RuleError('同编号库存条目已存在，不能覆盖其记录。')
        route = fields.get('route')
        if route not in PrescriptionCatalogueItem.Route.values:
            raise RuleError('请选择有效的药品目录用法类别。')
        values.update(strength=_text(fields.get('strength'), 60),
                      dose_unit=_text(fields.get('dose_unit'), 16), route=route,
                      price=_price(fields.get('price')))
    else:
        kind = fields.get('kind')
        if kind not in (StockItem.Kind.MATERIAL, StockItem.Kind.IMPLANT):
            raise RuleError('请选择耗材或植入材料。')
        values['kind'] = kind
    display = [('目录编号', values['code']), ('品项名称', values['name']), ('计量单位', values['unit'])]
    if action == 'ADD_DRUG':
        display.extend([('规格', values['strength']), ('本店单位计价', values['price'])])
    return Change(values, [action, values['code'], 'ABSENT'], display)


def catalogue_change(actor, clinic, action, fields, lock):
    if settings.ADC_CLINICAL_SYNTHETIC:
        raise PermissionDenied('正式目录仅可在正式配置中维护。')
    if action in ('ADD_DRUG', 'ADD_SUPPLY'):
        return _new_catalogue(action, clinic, fields)
    if action not in ('ENABLE_DRUG', 'DISABLE_DRUG', 'ENABLE_SUPPLY', 'DISABLE_SUPPLY'):
        raise RuleError('仅支持新增、启用或停用目录品项。')
    drug = action.endswith('_DRUG')
    rows = (PrescriptionCatalogueItem.objects if drug else StockItem.objects.filter(
        kind__in=(StockItem.Kind.MATERIAL, StockItem.Kind.IMPLANT)))
    row = _find(rows.filter(clinic=clinic, pk=fields.get('item')), lock)
    enabled = action.startswith('ENABLE')
    if enabled:
        _code(row.code)
        _text(row.name, 100)
    control = None if drug else StockItemAvailability.objects.filter(item=row).first()
    current = row.is_active if drug else (control is None or control.is_active)
    if enabled == current:
        raise RuleError('品项已处于所选状态，请核对当前目录。')
    return Change(dict(item=row.pk), [row.pk, current, control.revision if control else 0, _cursor(row)],
                  [('品项', row.name), ('原状态', '启用' if current else '停用'),
                   ('办理后', '启用' if enabled else '停用')], (row, control))


def _staff_authority(staff, role, clinic, lock):
    rows = RoleAssignment.objects.filter(user=staff, is_active=True, role=role)
    if role == 'DENTIST':
        rows = rows.filter(scope_kind='SELF_DENTIST', user__dentist__is_active=True)
    else:
        rows = rows.filter(scope_kind='CLINIC', clinic=clinic)
    return _find(rows, lock)


def _professional_window(staff, clinic, start, end, project, lock):
    rows = ProfessionalAuthorization.objects.filter(
        user=staff, clinic=clinic, state='APPROVED', valid_from__lte=start, valid_until__gte=end)
    if not settings.ADC_CLINICAL_SYNTHETIC:
        rows = rows.exclude(source_kind='SYNTHETIC')
    if project:
        scope = _find(rows.filter(can_read=True, service_id=project.service_id), lock)
        independent = _find(ClinicalReviewerAppointment.objects.filter(
            user=staff, clinic=clinic, is_active=True, valid_from__lte=start, valid_until__gte=end), lock)
        return [scope.pk, scope.revision, independent.pk, independent.revision]
    scope = _find(rows.filter(can_record=True), lock)
    return [scope.pk, scope.revision]


def _duty_rows(model, staff, clinic, kind, project):
    if project:
        return model.objects.filter(user=staff, project=project, kind=ExaminationDuty.Kind.REVIEW)
    return model.objects.filter(user=staff, clinic=clinic, kind=kind, revoked_at__isnull=True)


def duty_change(actor, clinic, action, fields, lock):
    kind = fields.get('kind')
    if action not in ('GRANT', 'REVOKE') or kind not in DUTIES:
        raise RuleError('只支持登记期限职责或提前撤回。')
    label, role, model = DUTIES[kind]
    staff = _find(UserAccount.objects.filter(pk=fields.get('staff'), is_superuser=False), False)
    if staff.pk == actor.pk:
        raise PermissionDenied('不能修改本人的专项职责。')
    project = _project(clinic, fields.get('project'), lock, allow_suspended=action == 'REVOKE') if kind == 'EXAM_REVIEW' else None
    if project and settings.ADC_CLINICAL_SYNTHETIC:
        raise PermissionDenied('限期检查审核仅可在门店正式配置中登记。')
    access = _staff_authority(staff, role, clinic, lock) if action == 'GRANT' else None
    rows = _duty_rows(model, staff, clinic, kind, project)
    old = (rows.select_for_update() if lock else rows).first()
    exists = old is not None and (not project or old.is_active)
    if action == 'REVOKE' and not exists:
        access = _staff_authority(staff, role, clinic, lock)
    values = dict(kind=kind, staff=staff.pk, project=project.pk if project else None)
    state = [staff.pk, staff.is_active, _cursor(staff), access.pk if access else None,
             project.operating_revision if project else None]
    if old:
        state.extend([old.pk, exists, old.valid_from, old.valid_until, _cursor(old)])
    display = [('人员编号', staff.pk), ('专项职责', label)]
    if project:
        display.append(('检查项目', project.name))
    if action == 'REVOKE':
        if not exists:
            raise RuleError('当前没有可撤回的专项职责。')
        display.extend([('原状态', '已登记'), ('办理后', '撤回')])
    else:
        if exists or not staff.is_active:
            raise RuleError('请先撤回原职责并确认在用人员，再登记新的有效期限。')
        if RoleAssignment.objects.filter(user=staff, role='SYSADMIN', is_active=True).exists():
            raise PermissionDenied('技术管理账号不在本店专项职责办理范围。')
        start, end = date_time(fields.get('start')), date_time(fields.get('end'))
        if start >= end or end <= timezone.now():
            raise RuleError('请核对专项职责的生效及失效时间。')
        if role == 'DENTIST':
            state.extend(_professional_window(staff, clinic, start, end, project, lock))
        if project:
            _effective_service(project)
        values.update(start=start.isoformat(), end=end.isoformat(),
                      reference=_code(fields.get('reference'), 120))
        display.extend([('原状态', '未登记'), ('办理后', '登记指定期限'),
                        ('生效时间', timezone.localtime(start)), ('失效时间', timezone.localtime(end))])
    return Change(values, state, display, (model, staff, project, old))


BUILDERS = {'examination': examination_change, 'catalogue': catalogue_change, 'duties': duty_change}


def prepare(actor, page, action, fields):
    clinic = _find(Clinic.objects.filter(pk=manager_clinic(actor), is_active=True), False)
    draft = BUILDERS[page](actor, clinic, action, fields, False)
    return proposal(actor, CONTRACT, ROLES, draft.payload(page, action, clinic.pk)), draft.display


def _save_catalogue(clinic, action, draft):
    data = draft.values
    if action == 'ADD_DRUG':
        row = PrescriptionCatalogueItem.objects.create(clinic=clinic, code=data['code'], name=data['name'],
            strength=data['strength'], dose_unit=data['dose_unit'], quantity_unit=data['unit'],
            route=data['route'], rehearsal_unit_price=Decimal(data['price']))
        StockItem.objects.create(clinic=clinic, code=row.code, name=row.name, unit=row.quantity_unit,
                                kind=StockItem.Kind.DRUG, prescription_item=row)
        return row
    if action == 'ADD_SUPPLY':
        return StockItem.objects.create(clinic=clinic, **data)
    row, availability = draft.target
    enabled = action.startswith('ENABLE')
    if action.endswith('_DRUG'):
        row.is_active = enabled
        row.save(update_fields=['is_active'])
    elif availability is None:
        StockItemAvailability.objects.create(item=row, is_active=enabled)
    else:
        availability.is_active = enabled
        availability.revision += 1
        availability.save(update_fields=['is_active', 'revision'])
    return row


def _save_duty(clinic, action, draft):
    model, staff, project, old = draft.target
    data = draft.values
    if action == 'REVOKE':
        field, value = ('is_active', False) if project else ('revoked_at', timezone.now())
        setattr(old, field, value)
        old.save(update_fields=[field])
        return old
    start, end = datetime.fromisoformat(data['start']), datetime.fromisoformat(data['end'])
    dates = dict(valid_from=start, valid_until=end)
    if project:
        row, _ = model.objects.update_or_create(user=staff, project=project, kind=ExaminationDuty.Kind.REVIEW,
                                                defaults=dict(is_active=True, reference=data['reference'], **dates))
        return row
    return model.objects.create(user=staff, clinic=clinic, kind=data['kind'], reference=data['reference'], **dates)


@business_errors
@transaction.atomic
@sensitive_variables()
def confirm(actor, page, token, password, confirmed):
    if settings.ADC_READ_ONLY:
        raise PermissionDenied('当前实例仅可查阅。')
    if confirmed is not True:
        raise RuleError('请明确确认办理。')
    payload = read_proposal(actor, CONTRACT, ROLES, token)
    data = payload['data']
    if data['page'] != page:
        raise RuleError('预览与当前办理事项不匹配。')
    ids = (data['values']['staff'],) if page == 'duties' else ()
    people = lock_people(actor, *ids)
    if not people[actor.pk].check_password(password):
        raise RuleError('当前账号密码不正确，未执行本次操作。')
    clinic_id = manager_clinic(actor)
    lock_clinic_grant(actor, clinic_id, ROLES)
    clinic = _find(Clinic.objects.filter(pk=clinic_id, is_active=True), True)
    action = data['action']
    draft = BUILDERS[page](actor, clinic, action, data['values'], True)
    if draft.payload(page, action, clinic.pk) != data:
        raise RuleError('办理对象或职责状态已经变化，请重新预览。')
    if page == 'examination':
        row = draft.target
        mode = ExaminationProject.Mode.SITE if action == 'ENABLE' else ExaminationProject.Mode.SUSPENDED
        change_site_project_mode(actor, row, mode)
    elif page == 'catalogue':
        row = _save_catalogue(clinic, action, draft)
    else:
        row = _save_duty(clinic, action, draft)
    summary = {'category': page, 'action': action, 'operation': payload['operation']}
    if page == 'duties' and action == 'GRANT':
        summary.update(valid_from=draft.values['start'], valid_until=draft.values['end'],
                       reference_digest=hashlib.sha256(draft.values['reference'].encode()).hexdigest())
    emit(actor, 'CLINIC_MAINTENANCE_CONFIRMED', row, summary=summary)
    return row

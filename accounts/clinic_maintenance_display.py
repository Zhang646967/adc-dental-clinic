"""Current-clinic options and read-only shortcuts for maintenance forms."""
from urllib.parse import urlencode

from django.conf import settings
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from accounts.clinic_maintenance import DUTIES
from accounts.models import RoleAssignment
from clinical.examination_models import ExaminationDuty, ExaminationProject
from clinical.models import ProfessionalAuthorization
from clinical.prescription_models import PrescriptionCatalogueItem, PrescriptionDuty
from registry.models import ClinicModuleActivation, ClinicModuleActivationRequest
from registry.module_activation_models import ModuleCode, OperatingMode, ReviewState
from supplies.models import NursingDuty, StockItem


ROLE_LABELS = {'DENTIST': '医师', 'PHARMACIST': '药师', 'NURSE': '护理'}


def cell(value, *, style='', tone=''):
    return {'value': value, 'style': style, 'tone': tone}


def row(*cells, label='', path='', **prefill):
    return {'cells': [value if isinstance(value, dict) else cell(value) for value in cells], 'label': label,
            'href': path + '?' + urlencode(prefill) if label else '', 'prefill': prefill if label else {}}


def table(title, headings, rows, *, action=False, empty='本店还没有相关记录。'):
    return {'title': title, 'headings': headings, 'rows': rows, 'action': action, 'empty': empty}


def status(label, tone):
    return cell(label, style='status-badge', tone=tone)


def identity(value):
    return cell(value, style='mono-id')


def _activation(clinic_id, actor_id):
    current = {record.module_code: record for record in ClinicModuleActivation.objects.filter(clinic_id=clinic_id)}
    states = []
    for code, label in ModuleCode.choices:
        mode = current[code].operating_mode if code in current else OperatingMode.DISABLED
        revision = current[code].operating_revision if code in current else 0
        tone = {OperatingMode.PRODUCTION: 'ok', OperatingMode.REHEARSAL: 'info'}.get(mode, 'muted')
        states.append(row(label, status(OperatingMode(mode).label, tone), cell(revision, style='num-cell')))

    requests = ClinicModuleActivationRequest.objects.filter(clinic_id=clinic_id).order_by('-pk')
    pending = requests.filter(state=ReviewState.PENDING).exclude(requested_by_id=actor_id)
    choices = {record.pk: f'#{record.pk} · {record.get_module_code_display()} · {record.get_operating_mode_display()}'
               for record in pending}
    history = [row(identity(record.pk), record.get_module_code_display(), record.get_operating_mode_display(),
                   status(record.get_state_display(), {ReviewState.PENDING: 'warn', ReviewState.APPROVED: 'ok',
                                                      ReviewState.REJECTED: 'danger'}[record.state]),
                   label='去复核' if record.pk in choices else '', flow='review', request_id=record.pk)
               for record in requests[:40]]
    return [table('当前生效状态', ('能力', '状态', '版本'), states),
            table('近期申请', ('编号', '能力', '目标', '结果'), history, action=True,
                  empty='本店还没有能力申请。需要调整权限时，可先申请启用或停用。')], {'request_id': choices}


def _project_rows(clinic_id):
    return ExaminationProject.objects.filter(service__department__clinic_id=clinic_id, is_active=True,
        operating_mode__in=(ExaminationProject.Mode.SITE, ExaminationProject.Mode.SUSPENDED)).select_related(
            'service__department').order_by('code', 'pk')


def _project_choices(projects):
    return {item.pk: f'{item.name} · {item.service.name}（#{item.pk}）' for item in projects}


def _project_table(projects, *, path=''):
    rows = []
    for item in projects[:80]:
        enabled = item.operating_mode == ExaminationProject.Mode.SITE
        can_change = not settings.ADC_CLINICAL_SYNTHETIC and (
            enabled or (item.service.is_active and item.service.department.is_active))
        rows.append(row(identity(item.pk), identity(item.code), item.name,
            status(item.get_operating_mode_display(), 'ok' if enabled else 'muted'),
            label=('暂停' if enabled else '启用') if can_change else '', path=path,
            flow='project', project=item.pk, action='DISABLE' if enabled else 'ENABLE'))
    return table('本店检查项目', ('编号', '代码', '名称', '状态'), rows, action=True,
                 empty='本店暂未设置可维护的检查项目。可先核对本店的预约服务。')


def _catalogue(clinic_id):
    groups = (
        ('DRUG', '药品', PrescriptionCatalogueItem.objects.filter(clinic_id=clinic_id).order_by('code', 'pk')),
        ('SUPPLY', '耗材', StockItem.objects.filter(clinic_id=clinic_id,
            kind__in=(StockItem.Kind.MATERIAL, StockItem.Kind.IMPLANT)).select_related('availability').order_by('code', 'pk')),
    )
    tables = []
    choices = {}
    for kind, title, items in groups:
        rows = []
        for item in items:
            if kind == 'DRUG':
                enabled, specification = item.is_active, item.strength
            else:
                control = getattr(item, 'availability', None)
                enabled, specification = control is None or control.is_active, item.unit
            action = f'{"DISABLE" if enabled else "ENABLE"}_{kind}'
            choices.setdefault(action, {})[item.pk] = f'{item.name} · {specification}（#{item.pk}）'
            if len(rows) < 80:
                rows.append(row(identity(item.pk), identity(item.code), item.name,
                    status('启用' if enabled else '停用', 'ok' if enabled else 'muted'),
                    label=('停用' if enabled else '启用') if not settings.ADC_CLINICAL_SYNTHETIC else '',
                    flow='status', item=item.pk, action=action))
        tables.append(table(title, ('编号', '目录编号', '品项', '状态'), rows, action=True,
                            empty=f'本店还没有{title}。有目录凭据后，可在上方新增。'))
    return tables, {'items_by_action': choices}


def _staff_name(user):
    return (user.dentist.name if user.dentist_id else user.get_full_name()) or '本店员工'


def _grant_staff(clinic_id, actor_id, now):
    grants = RoleAssignment.objects.filter(user__is_active=True, user__is_superuser=False, is_active=True)
    tech = grants.filter(role='SYSADMIN').values('user_id')
    medical = ProfessionalAuthorization.objects.filter(clinic_id=clinic_id, state='APPROVED',
        valid_from__lte=now, valid_until__gt=now).filter(Q(can_record=True) | Q(can_read=True, service__isnull=False))
    if not settings.ADC_CLINICAL_SYNTHETIC:
        medical = medical.exclude(source_kind='SYNTHETIC')
    grants = grants.exclude(user_id=actor_id).exclude(user_id__in=tech).filter(
        Q(role__in=('PHARMACIST', 'NURSE'), clinic_id=clinic_id, scope_kind='CLINIC') |
        Q(role='DENTIST', scope_kind='SELF_DENTIST', user__dentist__is_active=True,
          user_id__in=medical.values('user_id'))).select_related('user__dentist').order_by('user_id', 'role')
    names, roles = {}, {}
    for grant in grants:
        names[grant.user_id] = _staff_name(grant.user)
        roles.setdefault(grant.user_id, []).append(ROLE_LABELS[grant.role])
    return {key: (names[key], '、'.join(values)) for key, values in roles.items()}, tech


def _duties(clinic_id, actor_id, projects):
    now = timezone.now()
    staff, tech = _grant_staff(clinic_id, actor_id, now)
    options = {key: f'{name} · {role}（#{key}）' for key, (name, role) in staff.items()}
    staff_rows = [row(identity(key), name, role) for key, (name, role) in list(staff.items())[:80]]
    duty_rows, revocable = [], {}
    registered = (
        PrescriptionDuty.objects.filter(clinic_id=clinic_id, revoked_at__isnull=True),
        NursingDuty.objects.filter(clinic_id=clinic_id, revoked_at__isnull=True),
        ExaminationDuty.objects.filter(project__in=_project_rows(clinic_id), is_active=True, kind='REVIEW'),
    )
    for group in registered:
        for duty in group.exclude(user__is_superuser=True).exclude(user_id__in=tech).select_related(
                'user__dentist').order_by('pk'):
            project_id = getattr(duty, 'project_id', None)
            kind = 'EXAM_REVIEW' if project_id else duty.kind
            active = not duty.valid_until or duty.valid_from <= now < duty.valid_until
            can_revoke = active and duty.user.is_active and duty.user_id != actor_id and (
                not project_id or not settings.ADC_CLINICAL_SYNTHETIC)
            if can_revoke:
                revocable[duty.user_id] = f'{_staff_name(duty.user)} · {ROLE_LABELS[DUTIES[kind][1]]}（#{duty.user_id}）'
            params = {'project': project_id} if project_id else {}
            duty_rows.append(row(identity(duty.user_id), duty.get_kind_display(), identity(project_id) if project_id else '—',
                timezone.localtime(duty.valid_until) if duty.valid_until else '按既有委任有效期',
                label='提前撤回' if can_revoke else '', flow='REVOKE', kind=kind, staff=duty.user_id, **params))
    grant_projects = _project_choices(item for item in projects if item.operating_mode == ExaminationProject.Mode.SITE
                                      and item.service.is_active and item.service.department.is_active)
    return [table('本店关联人员', ('账号编号', '姓名', '角色'), staff_rows,
                  empty='本店还没有符合条件的人员。请先核对人员的在岗授权。'),
            table('已登记专项职责', ('账号编号', '职责', '检查项目编号', '失效时间'), duty_rows[:240], action=True,
                  empty='本店还没有登记专项职责。人员授权核对后，可在上方登记。'),
            _project_table(projects, path=reverse('clinic_examination_admin'))], {
                'GRANT': {'staff': options, 'project': grant_projects},
                'REVOKE': {'staff': revocable, 'project': _project_choices(projects)}}


def display(page, clinic_id, actor_id):
    if page == 'activation':
        return _activation(clinic_id, actor_id)
    if page == 'catalogue':
        return _catalogue(clinic_id)
    projects = list(_project_rows(clinic_id))
    if page == 'examination':
        return [_project_table(projects)], {'project': _project_choices(projects)}
    return _duties(clinic_id, actor_id, projects)


def read_prefill(tables, query, flow):
    for listing in tables:
        for record in listing['rows']:
            fields = record['prefill']
            if fields.get('flow') == flow and all(query.get(key) == str(value) for key, value in fields.items()):
                return {key: value for key, value in fields.items() if key != 'flow'}
    return {}

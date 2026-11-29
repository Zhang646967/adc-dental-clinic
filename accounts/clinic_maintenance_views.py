from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from accounts import clinic_maintenance as commands
from accounts import clinic_maintenance_forms as forms
from accounts.models import RoleAssignment
from adc_core.rules import RuleError
from clinical.examination_models import ExaminationDuty, ExaminationProject
from clinical.models import ProfessionalAuthorization
from clinical.prescription_models import PrescriptionCatalogueItem, PrescriptionDuty
from registry import module_activation as activation
from registry.models import Clinic, ClinicModuleActivation, ClinicModuleActivationRequest
from registry.module_activation_models import ModuleCode, OperatingMode, ReviewState
from supplies.catalogue_access import available_items
from supplies.models import NursingDuty, StockItem


PAGES = (
    ('clinic_module_admin', '能力启停'),
    ('clinic_examination_admin', '检查项目'),
    ('clinic_catalogue_admin', '药品与耗材'),
    ('clinic_duties_admin', '专项职责'),
)
NAVIGATION = dict(zip(('activation', 'examination', 'catalogue', 'duties'), PAGES))
INPUTS = {
    'activation': {
        'request': ('申请启停', forms.ActivationRequestForm),
        'review': ('独立复核', forms.ActivationReviewForm),
    },
    'examination': {'project': ('启用或暂停', forms.ProjectForm)},
    'catalogue': {
        'ADD_DRUG': ('新增药品', forms.DrugForm), 'ADD_SUPPLY': ('新增耗材', forms.SupplyForm),
        'status': ('启用或停用', forms.CatalogueStatusForm),
    },
    'duties': {'GRANT': ('登记期限', forms.DutyGrantForm), 'REVOKE': ('提前撤回', forms.DutyForm)},
}


def _module_tables(clinic_id, user_id):
    current = {row.module_code: row for row in ClinicModuleActivation.objects.filter(clinic_id=clinic_id)}
    states = [(label, current[code].get_operating_mode_display(), current[code].operating_revision)
              if code in current else (label, '停用', 0) for code, label in ModuleCode.choices]
    requests = ClinicModuleActivationRequest.objects.filter(clinic_id=clinic_id).order_by('-pk')[:40]
    history = [(row.pk, row.get_module_code_display(), row.get_operating_mode_display(), row.get_state_display(),
                '可复核' if row.state == ReviewState.PENDING and row.requested_by_id != user_id else '—') for row in requests]
    return [('当前生效状态', ('能力', '状态', '版本'), states),
            ('近期申请', ('编号', '能力', '目标', '结果', '操作状态'), history)]


def _project_table(clinic_id):
    return ExaminationProject.objects.filter(service__department__clinic_id=clinic_id,
        is_active=True, operating_mode__in=('SITE', 'SUSPENDED')).order_by('code', 'pk')


def _items_tables(clinic_id):
    drugs = PrescriptionCatalogueItem.objects.filter(clinic_id=clinic_id).order_by('code', 'pk')[:80]
    supplies = StockItem.objects.filter(clinic_id=clinic_id,
        kind__in=(StockItem.Kind.MATERIAL, StockItem.Kind.IMPLANT)).order_by('code', 'pk')
    active = set(available_items(supplies).values_list('pk', flat=True))
    columns = ('编号', '目录编号', '品项', '状态')
    return [('药品', columns, [(row.pk, row.code, row.name, '启用' if row.is_active else '停用') for row in drugs]),
            ('耗材', columns, [(row.pk, row.code, row.name, '启用' if row.pk in active else '停用') for row in supplies[:80]])]


def _duties_tables(clinic_id):
    grants = RoleAssignment.objects.filter(clinic_id=clinic_id, scope_kind='CLINIC',
        role__in=('PHARMACIST', 'NURSE'), is_active=True, user__is_active=True)
    doctors = ProfessionalAuthorization.objects.filter(clinic_id=clinic_id, user__is_active=True, state='APPROVED',
        valid_until__gt=timezone.now()).order_by().values_list('user_id', flat=True).distinct()
    candidates = sorted(set(grants.values_list('user_id', 'role')) | {(uid, 'DENTIST') for uid in doctors})
    names = {'DENTIST': '医师', 'PHARMACIST': '药师', 'NURSE': '护理'}
    staff = [(pk, names[role]) for pk, role in candidates[:80]]
    duties = []
    for model in (PrescriptionDuty, NursingDuty):
        rows = model.objects.filter(clinic_id=clinic_id, revoked_at__isnull=True).order_by('pk')[:80]
        duties.extend((row.user_id, row.get_kind_display(), '—', timezone.localtime(row.valid_until)) for row in rows)
    for row in ExaminationDuty.objects.filter(project__in=_project_table(clinic_id),
            is_active=True, kind=ExaminationDuty.Kind.REVIEW).order_by('pk')[:80]:
        end = timezone.localtime(row.valid_until) if row.valid_until else '按既有委任有效期'
        duties.append((row.user_id, row.get_kind_display(), row.project_id, end))
    projects = [(row.pk, row.name, row.get_operating_mode_display()) for row in _project_table(clinic_id)[:80]]
    return [('本店有关联的员工编号', ('账号编号', '角色'), staff),
            ('已登记专项职责', ('账号编号', '职责', '检查项目编号', '失效时间'), duties),
            ('本店检查项目', ('编号', '名称', '状态'), projects)]


def _tables(page, clinic_id, actor_id):
    if page == 'activation':
        return _module_tables(clinic_id, actor_id)
    if page == 'examination':
        return [('本店检查项目', ('编号', '代码', '名称', '状态'), [
            (row.pk, row.code, row.name, row.get_operating_mode_display()) for row in _project_table(clinic_id)[:80]])]
    if page == 'catalogue':
        return _items_tables(clinic_id)
    return _duties_tables(clinic_id)


def _preview(actor, clinic_id, page, flow, values):
    if page != 'activation':
        action = values.pop('action', flow)
        token, summary = commands.prepare(actor, page, action, dict(values))
        facts = dict(summary)
        change = None
        if '原状态' in facts and '办理后' in facts:
            change = {'label': '状态变化', 'before': facts.pop('原状态'), 'after': facts.pop('办理后')}
        return token, list(facts.items()), change
    if flow == 'request':
        data = activation.prepare_activation_request(actor=actor, **values)
        basis = data['reason']
    else:
        data = activation.prepare_activation_review(actor=actor, **values)
        basis = ClinicModuleActivationRequest.objects.get(pk=data['request_id'], clinic_id=clinic_id).reason
    before = OperatingMode(data['current_mode']).label
    requested = OperatingMode(data['operating_mode']).label
    summary = [('能力', ModuleCode(data['module_code']).label), ('申请依据', basis)]
    change = {'label': '门店能力状态', 'before': before, 'after': requested}
    if flow == 'review':
        summary.insert(0, ('复核决定', '通过' if data['decision'] == 'approve' else '驳回'))
        if data['decision'] == 'reject':
            change['after'] = before
            summary.append(('原申请目标', requested))
    else:
        change['after_label'] = '独立复核通过后'
    return data['proposal_token'], summary, change


def _confirm(actor, page, data):
    if page != 'activation':
        return commands.confirm(actor, page, data['proposal_token'], data['password'], data['confirmed'])
    if data['flow'] == 'request':
        method = activation.confirm_activation_request
    elif data['flow'] == 'review':
        method = activation.confirm_activation_review
    else:
        raise RuleError('该确认无法对应当前办理事项。')
    return method(actor=actor, proposal_token=data['proposal_token'],
                  operator_password=data['password'], confirmed=data['confirmed'])


@login_required
@never_cache
@sensitive_post_parameters()
@require_http_methods(('GET', 'POST'))
def clinic_maintenance(request, page):
    clinic_id = activation.manager_clinic(request.user)
    clinic = get_object_or_404(Clinic, pk=clinic_id, is_active=True)
    route, title = NAVIGATION[page]
    options = INPUTS[page]
    data = {'pages': PAGES, 'title': title, 'clinic': clinic, 'page': page,
            'actions': [(key, option[0]) for key, option in options.items()]}
    if request.method == 'POST' and request.POST.get('phase') == 'confirm':
        form = forms.ConfirmForm(request.POST)
        if form.is_valid():
            try:
                _confirm(request.user, page, form.cleaned_data)
            except (RuleError, ValidationError) as exc:
                form.add_error(None, exc)
            else:
                messages.success(request, '办理完成，已保留本次记录。')
                return redirect(route)
        return render(request, 'accounts/clinic_maintenance.html',
                      {**data, 'problem': form.errors, 'restart': True}, status=409)
    flow = request.POST.get('flow') if request.method == 'POST' else request.GET.get('flow')
    status = 400 if request.method == 'POST' else 200
    if flow in options:
        values = request.POST if request.method == 'POST' else None
        form = options[flow][1](values)
        data.update(flow=flow, form=form)
        if request.method == 'POST':
            status = 400
            if form.is_valid():
                try:
                    token, summary, change = _preview(request.user, clinic_id, page, flow, dict(form.cleaned_data))
                except (RuleError, ValidationError) as exc:
                    form.add_error(None, exc)
                else:
                    data.update(form=None, summary=summary, change=change, confirm=forms.ConfirmForm(
                        initial={'proposal_token': token, 'flow': flow}))
                    status = 200
    return render(request, 'accounts/clinic_maintenance.html',
                  {**data, 'tables': _tables(page, clinic_id, request.user.pk),
                   'readonly': settings.ADC_READ_ONLY}, status=status)

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from accounts import clinic_maintenance as commands
from accounts import clinic_maintenance_forms as forms
from accounts.clinic_maintenance_display import display, read_prefill
from adc_core.rules import RuleError
from registry import module_activation as activation
from registry.models import Clinic, ClinicModuleActivationRequest
from registry.module_activation_models import ModuleCode, OperatingMode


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


def _configure_form(form, page, flow, selections, requested_action):
    extra = {}
    if page == 'duties':
        selections = selections[flow]
    elif page == 'catalogue':
        if flow != 'status':
            return extra
        actions = dict(forms.CatalogueStatusForm.ACTIONS)
        scoped_items = selections['items_by_action']
        if not form.is_bound and requested_action not in actions:
            requested_action = next((action for action in actions if scoped_items.get(action)), next(iter(actions)))
        if requested_action in actions:
            form.fields['action'].choices = [(requested_action, actions[requested_action])]
            form.initial['action'] = requested_action
        selections = {'item': scoped_items.get(requested_action, {})}
        extra = {'catalogue_actions': actions.items(), 'catalogue_action': requested_action}
    for name, choices in selections.items():
        if name in form.fields:
            form.fields[name].widget.choices = [('', '请选择'), *choices.items()]
    return extra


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
    tables, selections = display(page, clinic_id, request.user.pk)
    flow = request.POST.get('flow') if request.method == 'POST' else request.GET.get('flow')
    status = 400 if request.method == 'POST' else 200
    if flow in options:
        values = request.POST if request.method == 'POST' else None
        initial = read_prefill(tables, request.GET, flow) if values is None else None
        form = options[flow][1](values, initial=initial)
        # Option lists describe current availability. The original command
        # still validates the posted integer, exact scope and business state.
        requested_action = (request.POST if values is not None else request.GET).get('action')
        data.update(_configure_form(form, page, flow, selections, requested_action), flow=flow, form=form)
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
                  {**data, 'tables': tables,
                   'readonly': settings.ADC_READ_ONLY}, status=status)

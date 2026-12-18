from django import forms
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render, resolve_url
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods

from accounts import mfa
from accounts.models import UserAccount
from accounts.sessions import LOGIN_CHANNEL_KEY, MFA_EPOCH_KEY
from adc_core.rules import RuleError


class PasswordForm(forms.Form):
    password = forms.CharField(label='当前账号密码', max_length=1024, strip=False,
                               widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'}))


class VerifyForm(PasswordForm):
    code = forms.CharField(label='动态口令或恢复码', max_length=40,
                           widget=forms.PasswordInput(attrs={'autocomplete': 'one-time-code'}))


class EnrollmentConfirmForm(VerifyForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['code'].label = '验证器生成的 6 位动态口令'


class ResetForm(PasswordForm):
    target_token = forms.CharField(widget=forms.HiddenInput, max_length=1500)
    confirmed = forms.BooleanField(label='我确认清除该账号的动态口令和恢复码，并让所有设备重新登录。')


def _allowed():
    if settings.ADC_READ_ONLY:
        raise PermissionDenied('当前模式无法办理账号安全操作。')


@sensitive_variables()
def _page(request, *, status=200, retry_after=None, **context):
    response = render(request, 'accounts/mfa.html', context, status=status)
    if retry_after is not None:
        response['Retry-After'] = str(retry_after)
    return response


def _finish_workspace(request):
    from portal.account_access import resume_service
    from portal.policies import has_patient_access
    from workspaces.activation import complete_login_workspace
    from workspaces.context import existing_context

    channel = request.session.get(LOGIN_CHANNEL_KEY)
    if not channel:
        existing = existing_context(request)
        channel = existing.login_channel if existing else 'STAFF'
    request.session[LOGIN_CHANNEL_KEY] = channel
    route = complete_login_workspace(request, channel=channel)
    if channel == 'PATIENT' and not route.startswith('mfa_'):
        return resume_service(request) or route if has_patient_access(request.user) else 'patient_account'
    return route


@login_required
@never_cache
@sensitive_post_parameters()
@sensitive_variables()
@csrf_protect
@require_http_methods(('GET', 'POST'))
def verify(request):
    _allowed()
    state = mfa.gate(request.user, request.session)
    if state != 'verify':
        return redirect('mfa_enroll' if state == 'enroll' else 'select_role')
    form = VerifyForm(request.POST if request.method == 'POST' else None)
    page = {'title': '核验动态口令', 'button': '核验并继续', 'form': form,
            'note': '输入当前密码和验证器上的动态口令。无法使用验证器时，可用一组未用过的恢复码。'}
    if request.method != 'POST' or not form.is_valid():
        return _page(request, status=200 if request.method == 'GET' else 400, **page)
    try:
        verified = mfa.verify(request.user, request.session, **form.cleaned_data)
    except mfa.MfaLimited as error:
        return _page(request, status=429, retry_after=error.retry_after, problem=str(error), **page)
    if not verified:
        return _page(request, status=400, problem='核验未通过，请检查密码与口令。', **page)
    request.session.cycle_key()
    return redirect(_finish_workspace(request))


@login_required
@never_cache
@sensitive_post_parameters()
@sensitive_variables()
@csrf_protect
@require_http_methods(('GET', 'POST'))
def enroll(request):
    _allowed()
    when_bound = mfa.gate(request.user, request.session)
    if when_bound == 'verify':
        return redirect('mfa_verify')
    if not when_bound and request.session.get(MFA_EPOCH_KEY) == request.user.session_epoch:
        return redirect('mfa_recovery')
    phase = request.POST.get('phase', 'start')
    if phase not in ('start', 'confirm'):
        return HttpResponseBadRequest()
    confirming = phase == 'confirm'
    form_type = EnrollmentConfirmForm if confirming else PasswordForm
    form = form_type(request.POST if request.method == 'POST' else None)
    page = {'title': '绑定动态口令', 'form': form, 'phase': phase,
            'button': '核验并启用' if confirming else '准备绑定',
            'note': '使用支持动态口令的验证器。绑定成功后，每次登录都需要核验。'}
    if request.method != 'POST' or not form.is_valid():
        return _page(request, status=200 if request.method == 'GET' else 400, **page)
    try:
        if not confirming:
            secret = mfa.begin_enrollment(request.user, request.session, **form.cleaned_data)
            if secret:
                return _page(request, **{**page, 'form': EnrollmentConfirmForm(), 'phase': 'confirm',
                                         'button': '核验并启用', 'secret': secret})
        else:
            codes = mfa.finish_enrollment(request.user, request.session, **form.cleaned_data)
            if codes:
                request.session.cycle_key()
                route = _finish_workspace(request)
                return _page(request, title='动态口令已启用', phase='done',
                             recovery_codes=codes, continue_url=resolve_url(route))
    except mfa.MfaLimited as error:
        return _page(request, status=429, retry_after=error.retry_after, problem=str(error), **page)
    except RuleError as error:
        return _page(request, title=page['title'], form=PasswordForm(), phase='start', button='重新开始',
                     problem=str(error), status=409)
    return _page(request, status=400, problem='核验未通过，请检查输入后重试。', **page)


@login_required
@never_cache
@sensitive_post_parameters()
@sensitive_variables()
@csrf_protect
@require_http_methods(('GET', 'POST'))
def recovery(request):
    _allowed()
    state = mfa.gate(request.user, request.session)
    if state == 'verify':
        return redirect('mfa_verify')
    if request.session.get(MFA_EPOCH_KEY) != request.user.session_epoch:
        return redirect('mfa_enroll')
    form = VerifyForm(request.POST if request.method == 'POST' else None)
    page = {'title': '重新生成恢复码', 'form': form, 'button': '重新生成并使旧码失效',
            'note': '生成后，旧恢复码将全部失效。请把新码存放在只有你能访问的位置。'}
    if request.method != 'POST' or not form.is_valid():
        return _page(request, status=200 if request.method == 'GET' else 400, **page)
    try:
        codes = mfa.regenerate_recovery_codes(request.user, request.session, **form.cleaned_data)
    except mfa.MfaLimited as error:
        return _page(request, status=429, retry_after=error.retry_after, problem=str(error), **page)
    if not codes:
        return _page(request, status=400, problem='核验未通过，请检查密码与口令。', **page)
    return _page(request, title='恢复码已重新生成', recovery_codes=codes, continue_url=resolve_url('select_role'))


@login_required
@never_cache
@sensitive_post_parameters()
@sensitive_variables()
@csrf_protect
@require_http_methods(('GET', 'POST'))
def admin_reset(request, pk):
    from accounts import governance

    _allowed()
    governance.require_technical(request.user)
    target = get_object_or_404(UserAccount, pk=pk)
    governance.protected_target(request.user, target)
    page = {'title': '重置动态口令', 'button': '确认重置', 'admin_reset': True,
            'note': '只在核实当事人的身份与请求后操作。重置后该账号的所有设备均须重新登录。'}
    if request.method == 'GET':
        try:
            token = mfa.reset_preview(request.user, target)
        except RuleError as error:
            return _page(request, status=409, problem=str(error), **page)
        return _page(request, form=ResetForm(initial={'target_token': token}), **page)
    form = ResetForm(request.POST)
    if not form.is_valid():
        return _page(request, status=400, form=form, **page)
    data = form.cleaned_data
    try:
        mfa.admin_reset(request.user, target.pk, data['password'], data['target_token'], data['confirmed'])
    except (RuleError, ValidationError) as error:
        return _page(request, status=409, form=form, problem=' '.join(getattr(error, 'messages', [str(error)])), **page)
    return redirect('account_manage_detail', pk=target.pk)

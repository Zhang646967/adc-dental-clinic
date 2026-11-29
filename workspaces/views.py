from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import render, redirect
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST
from django.utils import timezone
from accounts.models import UserAccount
from registry.models import Clinic
from accounts.policies import has_role
from workspaces.worklists import workspace_worklist
from workspaces.context import (ensure_context, available_roles, channel_roles, authorized_clinics,
    valid_context, attach, check_token, SESSION_KEY)
from workspaces.models import WorkspaceContext
from workspaces.rules import ROLES, CLINIC_ROLES

class WorkspaceLoginView(LoginView):
    login_channel='STAFF'
    def get_context_data(self, **kwargs):
        from portal.course_roles import public_trial_roles
        context = super().get_context_data(**kwargs)
        context['public_role_trial'] = bool(public_trial_roles())
        return context

    def get_success_url(self):
        return reverse('select_role')

    def form_valid(self, form):
        from portal.account_access import can_account_login
        from portal.policies import has_patient_access
        permitted=can_account_login(form.get_user()) if self.login_channel=='PATIENT' else any(
            r!='PATIENT' for r in available_roles(form.get_user()))
        if not permitted:
            form.add_error(None,'该账号尚未开通患者服务，请联系门店前台。' if self.login_channel=='PATIENT' else
                '该账号没有员工岗位，请使用患者登录入口。')
            return self.form_invalid(form)
        # Django performs authentication/session rotation, then our scoped activation.
        super().form_valid(form)
        from workspaces.activation import begin_login_workspace
        route=begin_login_workspace(self.request,channel=self.login_channel)
        if not route.startswith('mfa_') and self.login_channel=='PATIENT' and not has_patient_access(self.request.user):route='patient_account'
        return redirect(route)

@login_required
@require_GET
def select_role(request):
    ctx = ensure_context(request)
    current_roles = channel_roles(request.user,ctx)
    if len(current_roles) == 1 and valid_context(request.user, ctx):
        return redirect(ROLES[current_roles[0]][1])
    roles=[{'code':r,'label':ROLES[r][0]} for r in current_roles]
    return render(request,'workspaces/select_role.html',{'roles':roles})

@login_required
@require_POST
@transaction.atomic
def activate_role(request):
    from workspaces.activation import select_authorized_role
    route = select_authorized_role(request, request.POST.get('role'), request.POST.get('workspace_token', ''))
    from portal.booking_intent import destination_after_activation
    return redirect(destination_after_activation(request) or route)

@login_required
@require_GET
def select_clinic(request):
    ctx=request.workspace
    if ctx.role not in CLINIC_ROLES:raise PermissionDenied
    return render(request,'workspaces/clinics.html',{'clinics':authorized_clinics(request.user,ctx.role)})

@login_required
@require_POST
@transaction.atomic
def activate_clinic(request):
    UserAccount.objects.select_for_update().get(pk=request.user.pk)
    ctx=WorkspaceContext.objects.select_for_update().get(pk=request.workspace.pk,user=request.user)
    if not check_token(ctx,request.POST.get('workspace_token','')):raise PermissionDenied('诊所选择页已过期。')
    if not valid_context(request.user,ctx) or ctx.role not in CLINIC_ROLES:raise PermissionDenied
    try:clinic=authorized_clinics(request.user,ctx.role).get(pk=int(request.POST.get('clinic','0')))
    except (ValueError,TypeError,Clinic.DoesNotExist):raise PermissionDenied('没有目标诊所授权。')
    ctx.clinic=clinic;ctx.revision+=1;ctx.save();attach(request,ctx)
    return redirect(ROLES[ctx.role][1])

@login_required
@require_GET
def home(request):
    ctx=request.workspace
    if not valid_context(request.user,ctx):return redirect('select_role')
    if ctx.role=='PATIENT':return redirect('portal_home')
    if ctx.role in CLINIC_ROLES and ctx.clinic_id is None:return select_clinic(request)
    if ctx.role=='PHARMACIST':return redirect('prescription_review_queue')
    if ctx.role=='NURSE':return redirect('nursing_queue')
    data={'worklist':workspace_worklist(request.user)}
    if ctx.role in ('FRONT_DESK', 'DENTIST'):
        data['queue_counts'] = {group['key']: group['total'] for group in data['worklist']['groups']}
    if ctx.role=='FRONT_DESK':
        from clinical.continuity_selectors import coordination_counts
        data['continuity']=coordination_counts(request.user)
        from accounts.policies import bindings
        data['can_verify_identity']=bindings(request.user).filter(can_verify_patient_relationships=True).exists()
        data['can_verify_record_copies']=bindings(request.user).filter(clinic_id=request.workspace.clinic_id,can_verify_record_copies=True).exists()
        data['can_verify_medical_proxy']=bindings(request.user).filter(can_verify_medical_proxy_identity=True).exists()
        if data['can_verify_identity']:
            from portal.enrollment_models import PatientEnrollment
            data['enrollment_pending_count']=PatientEnrollment.objects.filter(clinic_id=ctx.clinic_id,state='PENDING').count()
    if ctx.role=='DENTIST':
        from clinical.continuity_selectors import doctor_lab_queue
        from clinical.recall_reviews import queue as recall_reviews
        data['recall_review_count']=recall_reviews(request.user).count()
        data['lab_review_count']=doctor_lab_queue(request.user).filter(state='RECEIVED').count()
    return render(request,{'DENTIST':'workspaces/doctor.html','FRONT_DESK':'workspaces/frontdesk.html',
        'MANAGER':'workspaces/manager.html','HQ':'workspaces/hq.html','FINANCE':'workspaces/finance.html',
        'SYSADMIN':'workspaces/technical.html'}[ctx.role],data)

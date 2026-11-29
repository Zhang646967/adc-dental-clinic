"""Public context contract. Database grants are re-read, never inferred from a token."""
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from accounts.models import RoleAssignment, UserAccount
from portal.models import PatientAccess
from workspaces.models import WorkspaceContext
from workspaces.rules import ROLES, CLINIC_ROLES, matches_context

SESSION_KEY = 'adc_workspace_id'
SALT = 'adc.workspace.v07'

def raw_bindings(user):
    if not user.is_authenticated:
        return RoleAssignment.objects.none()
    return RoleAssignment.objects.filter(user_id=user.pk, user__is_active=True, is_active=True)

def available_roles(user):
    if not user.is_authenticated or not UserAccount.objects.filter(pk=user.pk,is_active=True).exists():
        return []
    roles=set(raw_bindings(user).values_list('role',flat=True))
    for clinic_role in CLINIC_ROLES.intersection(roles):
        if not authorized_clinics(user, clinic_role).exists():
            roles.discard(clinic_role)
    if not UserAccount.objects.filter(pk=user.pk,dentist__is_active=True).exists():
        roles.discard('DENTIST')
    from portal.policies import has_patient_access
    if has_patient_access(user):
        roles.add('PATIENT')
    return [r for r in ROLES if r in roles]

def authorized_clinics(user, role):
    from registry.models import Clinic
    if role not in CLINIC_ROLES:
        return Clinic.objects.none()
    clinics = Clinic.objects.filter(is_active=True,pk__in=raw_bindings(user).filter(
        role=role,scope_kind='CLINIC').values('clinic_id')).order_by('clinic_code')
    if role == 'PHARMACIST':
        from clinical.prescription_access import active_duties
        from registry.module_activation import module_enabled_clinic_ids
        reviews = active_duties(user.pk, 'REVIEW').filter(clinic_id__in=module_enabled_clinic_ids('PRESCRIPTION'))
        dispensing = active_duties(user.pk, 'DISPENSE').filter(clinic_id__in=module_enabled_clinic_ids('DISPENSING'))
        clinics = clinics.filter(pk__in=(reviews | dispensing).values('clinic_id'))
    if role == 'NURSE':
        from registry.module_activation import module_enabled_clinic_ids
        from supplies.access import duties as nursing_duties
        clinics = clinics.filter(pk__in=module_enabled_clinic_ids('SUPPLIES_NURSING'))
        clinics = clinics.filter(pk__in=nursing_duties(user.pk).values('clinic_id'))
    return clinics

def existing_context(request):
    """Read a context owned by this user; public navigation must never create one."""
    key=request.session.get(SESSION_KEY)
    try:
        return WorkspaceContext.objects.filter(pk=key,user_id=request.user.pk).first() if key else None
    except (ValueError,TypeError,ValidationError,signing.BadSignature):
        return None

def ensure_context(request):
    ctx=existing_context(request)
    if ctx is None:
        ctx=WorkspaceContext.objects.create(user=request.user,login_channel='STAFF')
        request.session[SESSION_KEY]=str(ctx.pk)
    return ctx

def valid_context(user,ctx):
    if ctx.user_id!=user.pk or ctx.role not in available_roles(user):
        return False
    if ctx.login_channel=='PATIENT' and ctx.role!='PATIENT' or ctx.login_channel=='STAFF' and ctx.role=='PATIENT':
        return False
    if ctx.clinic_id is not None:
        return authorized_clinics(user,ctx.role).filter(pk=ctx.clinic_id).exists()
    return True

def channel_roles(user,ctx):
    roles=available_roles(user)
    if ctx.login_channel=='PATIENT':return [r for r in roles if r=='PATIENT']
    if ctx.login_channel=='STAFF':return [r for r in roles if r!='PATIENT']
    return roles  # Trusted non-HTTP command/test contexts; HTTP creation is explicit.

def attach(request,ctx):
    request.workspace=ctx
    # Only this middleware attaches the narrowing context to request.user.
    request.user._adc_workspace=ctx

def token_for(ctx):
    return signing.dumps({'key':str(ctx.pk),'uid':ctx.user_id,'role':ctx.role,
        'clinic':ctx.clinic_id,'revision':ctx.revision},salt=SALT)

def check_token(ctx,token):
    try:
        payload=signing.loads(token,salt=SALT,max_age=8*3600)
    except (signing.BadSignature,TypeError,ValueError):
        return False
    return matches_context(payload,ctx.pk,ctx.user_id,ctx.role,ctx.clinic_id,ctx.revision)

def require_active(user, roles, clinic_id=None):
    """Narrow an HTTP actor. Trusted management/tests without context still need RBAC."""
    ctx=getattr(user,'_adc_workspace',None)
    if ctx is not None:
        if not valid_context(user,ctx) or ctx.role not in roles:
            raise PermissionDenied('请切换到有权限的工作身份后再操作。')
        if ctx.role in CLINIC_ROLES and (ctx.clinic_id is None or (clinic_id is not None and ctx.clinic_id!=clinic_id)):
            raise PermissionDenied('请先在工作台选择正确的诊所。')

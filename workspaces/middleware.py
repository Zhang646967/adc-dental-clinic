"""HTTP workspace boundary: role, scope, stale tabs and typed route allowlists."""
from django.db import transaction
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import resolve, Resolver404
from accounts.models import UserAccount
from adc_core.rules import RuleError
from workspaces.context import (ensure_context, attach, valid_context, check_token, SESSION_KEY)
from workspaces.models import WorkspaceContext
from workspaces.rules import CLINIC_ROLES, ROLES

PUBLIC={'system_entry','public_home','public_services','public_service_detail','public_service_guide','public_clinics',
        'login','portal_login','logout','health','mini_session','mini_login','mini_logout','mini_public_discovery','mini_public_service',
        'staff_course_role','mini_course_role'}
ROLE_FREE={'select_role','activate_role','own_password_change'}
# These account-bound views check their own channel and related-account scope.
# Unsafe requests still pass workspace-token and command authorization below.
ROLE_FREE.update({'portal_medical_authorizations','portal_medical_proxy','mini_medical_authorizations','mini_medical_authorization'})
PUBLIC.update({'patient_local_login','patient_account','patient_account_activate','patient_enrollment_new','patient_enrollment_edit',
    'patient_enrollment_submit_confirm','patient_enrollment_withdraw','mini_account_local_login','mini_account_profile','mini_account_phone',
    'mini_account_unlink','mini_account_password','mini_account_activate','mini_enrollment_preview','mini_enrollment_confirm','mini_enrollment_withdraw'})
PUBLIC.update({'patient_sms_login','patient_sms_bind','patient_wechat_start','patient_wechat_callback',
    'mini_wechat_login','mini_wechat_bind','mini_sms_send','mini_sms_confirm','mini_wechat_phone','mini_sms_bind_send','mini_sms_bind_confirm'})
PUBLIC.update({'patient_wechat_qr_start','patient_wechat_qr_status','patient_wechat_qr_image','patient_wechat_qr_complete',
    'mini_web_login','patient_sms_captcha','mini_sms_captcha'})
# Copy-account routes apply their own channel, account token and per-application scope.
PUBLIC.update({'portal_record_copies','portal_record_copy_new','portal_record_copy','portal_record_copy_confirm','portal_record_copy_download',
    'mini_record_copies','mini_record_copy_options','mini_record_copy_submit','mini_record_copy_confirm','mini_record_copy_download','mini_record_copy','mini_record_copy_action'})
ROLE_HOME={'manager_home','frontdesk_home','prescription_review_queue','dispensing_queue','nursing_queue','select_clinic','activate_clinic'}
# These views own exact medical-step authorization. Appointment authority is a
# different contract; role/workspace/CSRF checks still run below.
MEDICAL_SUBJECT_ROUTES={'portal_home','portal_medical_authorizations','portal_medical_proxy',
    'mini_medical_authorizations','mini_medical_authorization','mini_medical_authorization_preview','mini_medical_authorization_confirm',
    'portal_plans','portal_plan','portal_plan_decision','mini_plans','mini_plan','mini_plan_decision_preview','mini_plan_decision_confirm',
    'portal_consent','mini_consent','mini_consent_preview','mini_consent_confirm'}
SELF_REPORT_ROUTES = {'portal_examination', 'portal_report_notices', 'portal_report_notice_read',
    'mini_examination', 'mini_report_notices', 'mini_report_notice_read'}
SELF_REPORT_MESSAGE = '检查报告与提醒仅限患者本人查看。请由患者本人登录后办理。'
ALL=set(ROLES)
ROUTES={
 'clinical_examinations':{'DENTIST'},'clinical_examination':{'DENTIST'},
 'clinical_examination_visit':{'DENTIST'},'clinical_examination_progress':{'FRONT_DESK'},
 'clinical_examination_order_confirm':{'DENTIST'},'clinical_examination_confirm':{'DENTIST'},
 'stock_queue':{'MANAGER','PHARMACIST'},'stock_receive':{'MANAGER','PHARMACIST'},
 'stock_detail':{'MANAGER','PHARMACIST'},'nursing_queue':{'NURSE'},'nursing_detail':{'NURSE'},'sterile_packs':{'NURSE'},
 'dispensing_queue':{'PHARMACIST'},'dispensing_detail':{'PHARMACIST'},'dispensing_confirm':{'PHARMACIST'},
 'prescription_visit':{'DENTIST'},'prescription_review_queue':{'PHARMACIST'},
 'prescription_detail':{'DENTIST','PHARMACIST'},'prescription_confirm':{'DENTIST','PHARMACIST'},
 'record_copies':{'FRONT_DESK','DENTIST'},'record_copy_new':{'FRONT_DESK'},'record_copy_detail':{'FRONT_DESK','DENTIST'},'record_copy_confirm':{'FRONT_DESK','DENTIST'},
 'clinical_archives':{'DENTIST'},'clinical_archive':{'DENTIST'},'clinical_archive_submission':{'DENTIST'},
 'clinical_archive_amendment':{'DENTIST'},'clinical_archive_confirm':{'DENTIST'},
 'clinical_archive_download':{'DENTIST'},'clinical_archive_manifest':{'DENTIST'},
 'clinical_archive_summary':{'FRONT_DESK','MANAGER','HQ'},
 'medical_proxies':{'FRONT_DESK','DENTIST'},'medical_proxy_new':{'FRONT_DESK'},'medical_proxy_detail':{'FRONT_DESK','DENTIST'},
 'clinical_preflight':{'DENTIST'},'clinical_retrospective':{'DENTIST'},'clinical_control_rules':{'DENTIST'},'clinical_gaps':{'DENTIST'},'clinical_gap_detail':{'DENTIST'},
 'clinical_consents':{'DENTIST'},'clinical_consent':{'DENTIST'},
 'clinical_documents':{'DENTIST'},'clinical_document':{'DENTIST'},'clinical_document_preview':{'DENTIST'},
 'clinical_document_confirm':{'DENTIST'},'clinical_document_compare':{'DENTIST'},'clinical_document_print':{'DENTIST'},
 'fund_transfers':{'FINANCE'},'fund_transfer_new':{'FINANCE'},'fund_transfer_detail':{'FINANCE'},'fund_transfer_review':{'FINANCE'},
 'insurance_settlements':{'FRONT_DESK','FINANCE'},'insurance_settlement_new':{'FRONT_DESK'},
 'insurance_settlement_detail':{'FRONT_DESK','FINANCE'},'insurance_settlement_query':{'FRONT_DESK','FINANCE'},
 'insurance_settlement_review':{'FINANCE'},
 'insurance_cancellation_new':{'FRONT_DESK','FINANCE'},'insurance_cancellation_query':{'FRONT_DESK','FINANCE'},
 'insurance_cancellation_review':{'FINANCE'},
 'fund_claims':{'FINANCE'},'fund_claim_detail':{'FINANCE'},'fund_allocation_new':{'FINANCE'},
 'fund_allocation_detail':{'FINANCE'},'fund_allocation_review':{'FINANCE'},
 'fund_issues':{'FINANCE'},'fund_issue_new':{'FINANCE'},'fund_issue_detail':{'FINANCE'},'fund_issue_followup':{'FINANCE'},
 'insurance_home':{'FRONT_DESK','MANAGER','FINANCE','HQ'},
 'insurance_catalogue':{'FRONT_DESK','MANAGER','FINANCE'},'insurance_source':{'FRONT_DESK','MANAGER','FINANCE'},
 'insurance_import':{'FINANCE'},'insurance_resubmit':{'FINANCE'},'insurance_arrangement_new':{'MANAGER'},'insurance_mapping_new':{'MANAGER'},
 'insurance_eligibility':{'FRONT_DESK'},'insurance_detail':{'MANAGER','FINANCE'},
 'insurance_review':{'FINANCE'},'insurance_disable':{'MANAGER','FINANCE'},
 'patient_enrollment_list':{'FRONT_DESK'},'patient_enrollment_detail':{'FRONT_DESK'},'patient_enrollment_review_confirm':{'FRONT_DESK'},
 'branch_directory_maintain':{'MANAGER'},
 'clinical_recalls':{'FRONT_DESK'},'clinical_recall_claim':{'FRONT_DESK'},'clinical_recall_detail':{'FRONT_DESK'},'clinical_recall_action':{'FRONT_DESK'},
 'clinical_dentist_recalls':{'DENTIST'},'clinical_dentist_recall':{'DENTIST'},
 'clinical_labs':{'FRONT_DESK'},'clinical_lab_detail':{'FRONT_DESK'},'clinical_lab_action':{'FRONT_DESK'},
 'clinical_doctor_labs':{'DENTIST'},'clinical_doctor_lab_action':{'DENTIST'},'clinical_doctor_lab_queue':{'DENTIST'},'clinical_coordination_summary':{'MANAGER','HQ'},
 'clinical_plans':{'DENTIST'},'clinical_plan_detail':{'DENTIST'},'clinical_plan_preview':{'DENTIST'},
 'clinical_plan_decision':{'DENTIST'},'clinical_actual':{'DENTIST'},'clinical_actual_void':{'DENTIST'},
 'clinical_next_visit':{'DENTIST'},'clinical_next_withdraw':{'DENTIST'},
 'clinical_next_list':{'FRONT_DESK'},'clinical_next_link':{'FRONT_DESK'},
 'portal_plans':{'PATIENT'},'portal_plan':{'PATIENT'},'portal_plan_decision':{'PATIENT'},
 'clinical_worklist':{'DENTIST'},'clinical_encounter':{'DENTIST'},'clinical_interview_history':{'DENTIST'},
 'clinical_record_preview':{'DENTIST'},'clinical_record_confirm':{'DENTIST'},
 'clinical_authority_home':{'MANAGER','DENTIST'},'clinical_authority_detail':{'MANAGER','DENTIST'},
 'clinical_authority_new':{'MANAGER'},'clinical_authority_action':{'DENTIST'},
 'clinical_authority_activate':{'DENTIST'},'clinical_authority_confirm':{'MANAGER','DENTIST'},
 'clinical_referrals':{'DENTIST','FRONT_DESK','MANAGER','PATIENT'},
 'clinical_referral_detail':{'DENTIST','FRONT_DESK','MANAGER','PATIENT'},
 'clinical_referral_action':{'DENTIST','FRONT_DESK','MANAGER','PATIENT'},
 'clinical_referral_confirm':{'DENTIST','FRONT_DESK','MANAGER','PATIENT'},
 'clinical_referral_new':{'DENTIST'},'clinical_referral_record':{'DENTIST'},
 'patient_relationships':{'FRONT_DESK'},'patient_relationship_create':{'FRONT_DESK'},
 'patient_relationship_detail':{'FRONT_DESK'},'patient_relationship_action':{'FRONT_DESK'},'patient_relationship_confirm':{'FRONT_DESK'},
 'service_content_home':{'MANAGER'},'service_content_preview':{'MANAGER'},
 'schedule_calendar':{'FRONT_DESK'},
 'reception_list':{'FRONT_DESK'},'reception_create':{'FRONT_DESK'},'reception_detail':{'FRONT_DESK'},
 'resource_mapping':{'MANAGER'},'resource_catalogue':{'MANAGER'},'resource_config':{'MANAGER'},'resource_candidates':{'FRONT_DESK'},
 'resource_coordination_list':{'MANAGER','FRONT_DESK'},'resource_coordination_detail':{'FRONT_DESK'},'resource_summary':{'HQ','MANAGER'},
 'cancellation_analysis':{'MANAGER','HQ'},'cancellation_followups':{'FRONT_DESK'},
 'cancellation_followup':{'FRONT_DESK'},'appointment_improvements':{'MANAGER','FRONT_DESK'},
 'appointment_improvement_detail':{'MANAGER','FRONT_DESK'},'appointment_improvement_new':{'MANAGER'},
 'appointment_improvement_step':{'MANAGER','FRONT_DESK'},
 'payment_accounts':{'MANAGER','FINANCE'},'payment_account_new':{'FINANCE'},'payment_account_state':{'FINANCE'},
 'reconciliation_home':{'MANAGER','FINANCE','HQ'},'statement_template':{'MANAGER'},'statement_import':{'MANAGER'},
 'statement_batch':{'MANAGER','FINANCE'},'statement_match':{'MANAGER','FINANCE'},
 'reconciliation_match':{'MANAGER','FINANCE'},'reconciliation_review':{'FINANCE'},
 'cash_evidence_edit':{'FRONT_DESK','MANAGER'},'cash_evidence_review':{'FINANCE'},
 'maintenance_list':{'MANAGER','FINANCE','HQ'},'maintenance_detail':{'MANAGER','FINANCE','HQ'},
 'maintenance_create':{'MANAGER'},'maintenance_action':{'MANAGER'},
 'daily_close_list':{'MANAGER','FINANCE','HQ'},'daily_close_detail':{'MANAGER','FINANCE','HQ'},
 'daily_close_request':{'MANAGER'},'daily_close_review':{'FINANCE'},
 'equipment_cost_queue':{'MANAGER','FINANCE','HQ'},'equipment_cost_history':{'MANAGER','FINANCE','HQ'},
 'equipment_cost_request':{'MANAGER'},'equipment_cost_review':{'FINANCE'},
 'equipment_expenses':{'MANAGER','FINANCE','HQ'},'equipment_schedule':{'MANAGER'},
 'equipment_list':{'MANAGER','FINANCE','HQ'},'equipment_detail':{'MANAGER','FINANCE','HQ'},
 'equipment_register':{'MANAGER'},'equipment_change':{'MANAGER'},
 'cash_list':{'FRONT_DESK','MANAGER','FINANCE','HQ'},'cash_detail':{'FRONT_DESK','MANAGER','FINANCE'},
 'cash_invoice_request':{'FRONT_DESK'},'cash_advance_request':{'FRONT_DESK'},'cash_advance_refund':{'FRONT_DESK'},
 'cash_equipment_request':{'MANAGER'},
 'advance_allocation_list':{'FRONT_DESK','FINANCE'},'advance_allocation_detail':{'FRONT_DESK','FINANCE'},
 'advance_allocation_new':{'FRONT_DESK'},'advance_allocation_review':{'FINANCE'},
 'advance_reverse_line':{'FRONT_DESK'},'advance_reversal_review':{'FINANCE'},
 'advance_reversal_list':{'FRONT_DESK','FINANCE'},'advance_reversal_detail':{'FRONT_DESK','FINANCE'},
 'cash_reversal':{'FRONT_DESK','MANAGER'},'cash_review':{'FINANCE'},
 'cash_receivables':{'FRONT_DESK','FINANCE','HQ'},
 'notification_inbox':{'MANAGER','FRONT_DESK'},
 'notification_read':{'MANAGER','FRONT_DESK'},
 'notification_status':{'MANAGER'},
 'notification_retry':{'MANAGER'},
 'coordination_task_list':{'MANAGER','FRONT_DESK'},
 'coordination_task_detail':{'MANAGER','FRONT_DESK'},
 'coordination_task_open':{'MANAGER','FRONT_DESK'},
 'coordination_task_action':{'MANAGER','FRONT_DESK'},
 'coordination_task_confirm_new':{'MANAGER','FRONT_DESK'},
 'coordination_task_confirm':{'MANAGER','FRONT_DESK'},
 'intake_change':{'FRONT_DESK'},'intake_confirm':{'FRONT_DESK'},
 'front_coordination_list':{'FRONT_DESK'},'front_coordination_detail':{'FRONT_DESK'},
 'availability_list':{'FRONT_DESK'},'availability_detail':{'FRONT_DESK'},
 'availability_change':{'FRONT_DESK'},'availability_confirm':{'FRONT_DESK'},
 'directory_home':{'SYSADMIN'},'directory_list':{'SYSADMIN'},'directory_detail':{'SYSADMIN'},
 'directory_create':{'SYSADMIN'},'directory_confirm':{'SYSADMIN'},
 'directory_attach':{'SYSADMIN'},'directory_withdraw_preview':{'SYSADMIN'},
 'patient_contact_edit':{'FRONT_DESK'},'patient_contact_confirm':{'FRONT_DESK'},
 'guide_result_wait':{'PATIENT','FRONT_DESK'},
 'catalogue_list':{'FINANCE','HQ'},'catalogue_create':{'FINANCE'},'catalogue_price':{'FINANCE'},
 'account_manage_list':{'SYSADMIN'},'account_manage_detail':{'SYSADMIN'},
 'account_manage_create':{'SYSADMIN'},'account_manage_change':{'SYSADMIN'},
 'clinic_module_admin':{'MANAGER'},'clinic_examination_admin':{'MANAGER'},
 'clinic_catalogue_admin':{'MANAGER'},'clinic_duties_admin':{'MANAGER'},
 'dashboard':ALL,'doctor_home':{'DENTIST'},'frontdesk_home':{'FRONT_DESK'},
 'manager_home':{'MANAGER'},'hq_home':{'HQ'},'finance_home':{'FINANCE'},'technical_home':{'SYSADMIN'},
 'select_clinic':CLINIC_ROLES,'activate_clinic':CLINIC_ROLES,
 'patients':{'FRONT_DESK','DENTIST'},'patient_create':{'FRONT_DESK'},'patient_lookup':{'FRONT_DESK'},
 'patient_detail':{'FRONT_DESK','DENTIST'},'visits':{'FRONT_DESK','DENTIST','MANAGER','HQ'},
 'visit_detail':{'FRONT_DESK','DENTIST'},'visit_create':{'FRONT_DESK'},'visit_reschedule':{'FRONT_DESK'},
 'slot_create':{'FRONT_DESK'},'care_workspace':{'DENTIST'},'care_complete':{'DENTIST'},
 'invoice_detail':{'FRONT_DESK','DENTIST','FINANCE'},'corrections':{'DENTIST','FINANCE'},
 'correction_create':{'DENTIST'},'correction_detail':{'DENTIST','FINANCE'},
 'finance_quarters':{'FINANCE','HQ'},'quarter_detail':{'FINANCE','HQ'},'quarter_cost':{'FINANCE'},'quarter_export':{'FINANCE','HQ'},
 'operations_dashboard':{'MANAGER','HQ'},'staff_assistant':{'FRONT_DESK','DENTIST','MANAGER','HQ','FINANCE','PHARMACIST','NURSE'},
 'guide_index':ALL,'guide_task':ALL,
 'waitlist':{'PATIENT','FRONT_DESK','MANAGER'},'waitlist_join':{'PATIENT','FRONT_DESK'},
 'waitlist_withdraw':{'PATIENT','FRONT_DESK'},'wait_offer':{'PATIENT','FRONT_DESK'},
 'schedule_plans':{'FRONT_DESK'},'schedule_plan':{'FRONT_DESK'},'expire_offers':{'MANAGER','FRONT_DESK'},
}

PUBLIC.update({'public_clinic_detail','public_dentists','public_dentist_detail','profile_media',
    'mini_public_clinic','mini_public_dentists','mini_public_dentist','mini_public_index','mini_public_services'})
ROUTES.update({
    'profile_home':{'DENTIST','MANAGER'},'profile_edit':{'DENTIST','MANAGER'},'profile_upload':{'DENTIST','MANAGER'},
    'profile_confirm':{'DENTIST','MANAGER'},'profile_transition':{'DENTIST','MANAGER'},
    'profile_affiliation':{'MANAGER'},'profile_affiliation_confirm':{'MANAGER'},
    'profile_roster_transition':{'MANAGER'},'profile_review':{'MANAGER'},'profile_review_confirm':{'MANAGER'},
    'profile_coordination':{'FRONT_DESK','MANAGER'},
    'management_home':{'FRONT_DESK','DENTIST','MANAGER','FINANCE','HQ'},
    'management_cost_new':{'MANAGER','FINANCE'},'management_action':{'MANAGER','FINANCE'},
    'management_confirm':{'MANAGER','FINANCE'},'management_retained':{'MANAGER','FINANCE','HQ'},
    'management_chain':{'FINANCE','HQ'},
})

def route_roles(name,kwargs):
    if name=='assistant_api':
        return {'PATIENT'} if kwargs.get('audience')=='patient' else {'FRONT_DESK','DENTIST','MANAGER','HQ','FINANCE','PHARMACIST','NURSE'}
    if name and name.startswith(('portal_', 'mini_')): return {'PATIENT'}
    return ROUTES.get(name,set())

class WorkspaceMiddleware:
    def __init__(self,get_response):self.get_response=get_response
    def error(self,request,text,status=403):
        if request.path.startswith('/api/mini/v1/'):
            from portal.mini_api import result
            return result(request,status=status,code='WORKSPACE_CHANGED',message=text)
        if request.path.startswith('/api/'):
            return JsonResponse({'error':text},status=status)
        return render(request,'workspaces/error.html',{'problem':text},status=status)

    def patient_scope(self, request, *, report_only=False):
        from portal.policies import PatientSelfRequired, SubjectRequired, patient_access
        try:
            patient_access(request.user, self_only=report_only)
        except PatientSelfRequired:
            if request.path.startswith('/api/mini/'):
                from portal.mini_api import result
                return result(request, status=403, code='REPORT_SELF_REQUIRED', message=SELF_REPORT_MESSAGE)
            return render(request, 'portal/report_self_required.html', {
                'message': SELF_REPORT_MESSAGE, 'request_id': request.adc_request_id}, status=403)
        except (SubjectRequired, RuleError) as exc:
            if not report_only and isinstance(exc, RuleError):
                raise
            if request.path.startswith('/api/mini/'):
                from portal.mini_api import result
                return result(request, status=409, code='SUBJECT_REQUIRED', message=str(exc))
            if request.method not in ('GET', 'HEAD', 'OPTIONS'):
                return self.error(request, str(exc), 409)
            return redirect('portal_subjects')
        except PermissionDenied:
            return self.error(request, '当前就诊权限不包含此项业务，请选择具有相应权限的就诊人。')

    def __call__(self,request):
        try: match=resolve(request.path_info)
        except Resolver404:return self.get_response(request)
        name=match.url_name
        # Keep external WeChat exchanges outside the password limiter's transaction.
        if request.method == 'POST' and name in {
            'login', 'portal_login', 'mini_login', 'patient_local_login', 'mini_account_local_login',
        }:
            from accounts.password_limits import guard_password_login
            return guard_password_login(request, self.get_response, route=name)
        if name in PUBLIC or not request.user.is_authenticated:
            return self.get_response(request)
        ctx=ensure_context(request);attach(request,ctx)
        unsafe=request.method not in ('GET','HEAD','OPTIONS')
        # The command's require_writable locks user + context and rechecks revision.
        # Keeping report reads and external AI outside that transaction avoids lock leaks.
        return self.dispatch(request,match,ctx,unsafe=unsafe)
    def dispatch(self,request,match,ctx,unsafe):
        name=match.url_name
        if name not in ROLE_FREE:
            if not valid_context(request.user,ctx):
                if unsafe:return self.error(request,'身份已失效或未选择。请返回身份选择页。',409)
                if request.path.startswith('/api/'):
                    return self.error(request,'患者身份已失效，请重新登录后核对。',409)
                return redirect('select_role')
            if ctx.role not in route_roles(name,match.kwargs):
                return self.error(request,'此页面不属于当前工作台。请通过“切换身份”选择已授权身份。')
            if ctx.role in CLINIC_ROLES and ctx.clinic_id is None and name not in ROLE_HOME and name not in {'dashboard','guide_index','guide_task'}:
                if unsafe:return self.error(request,'尚未选择诊所；本次操作未执行。',409)
                return redirect(ROLES[ctx.role][1])
        if ctx.role=='PATIENT' and name not in ROLE_FREE | MEDICAL_SUBJECT_ROUTES | SELF_REPORT_ROUTES | {'portal_subjects','mini_subjects','mini_subject_select'}:
            denied = self.patient_scope(request)
            if denied is not None:
                return denied
        if unsafe:
            token=request.headers.get('X-ADC-Workspace','') if name=='assistant_api' or (name and name.startswith('mini_')) else request.POST.get('workspace_token','')
            if not check_token(ctx,token):
                return self.error(request,'工作身份或诊所已切换，或页面已过期。本次操作未执行；请刷新后核对再提交。',409)
        if name in SELF_REPORT_ROUTES:
            denied = self.patient_scope(request, report_only=True)
            if denied is not None:
                return denied
        return self.get_response(request)

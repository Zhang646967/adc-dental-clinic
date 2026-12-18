from django.conf import settings
from django.db import DatabaseError, transaction
from django.urls import reverse
from accounts.policies import has_role,bindings
from clinical.examination_access import workflows_available
from workspaces.rules import ROLES, CLINIC_ROLES
from workspaces.context import token_for, available_roles,channel_roles, valid_context, authorized_clinics
from workspaces.models import WorkspaceContext

NAV={
 'PATIENT':[('portal_home','服务首页'),('portal_slots','预约时间'),('portal_appointments','我的预约与账单'),('waitlist','我的候补'),('portal_assistant','操作问答')],
 'FRONT_DESK':[('patient_relationships','患者关系与代约'),('schedule_calendar','日周排班'),('availability_list','出诊维护'),('schedule_plans','发布候补邀约'),('reception_list','电话接待与联系'),('resource_candidates','服务与资源查询'),('resource_coordination_list','资源故障协调'),('cash_receivables','应收核对'),('cash_list','收款与退款核对'),('frontdesk_home','接待首页'),('visits','预约与到诊'),('front_coordination_list','出诊协调'),('coordination_task_list','协调任务'),('notification_inbox','站内消息'),('patients','患者档案'),('patient_lookup','跨店患者识别'),('visit_create','创建预约'),('waitlist','候补协调'),('staff_assistant','操作问答')],
 'DENTIST':[('doctor_home','接诊首页'),('visits','本人接诊'),('patients','相关患者'),('corrections','我的更正申请'),('staff_assistant','操作问答')],
 'MANAGER':[('service_content_home','患者服务内容'),('resource_summary','接待与资源汇总'),('resource_catalogue','诊疗资源目录'),('resource_coordination_list','资源影响清单'),('reconciliation_home','渠道对账与差异'),('payment_accounts','本店渠道账户'),('maintenance_list','维护工单与验收'),('daily_close_list','日结对账与交接'),('equipment_list','设备管理'),('equipment_expenses','设备费用逐笔核对'),('equipment_cost_queue','费用补正审核'),('manager_home','本店概览'),('visits','预约运营'),('coordination_task_list','协调任务'),('notification_inbox','站内消息'),('waitlist','本店候补'),('operations_dashboard','本店运营分析'),('staff_assistant','操作问答')],
 'HQ':[('resource_summary','接待与资源汇总'),('reconciliation_home','渠道对账汇总'),('maintenance_list','维护工单与验收'),('daily_close_list','日结对账与交接'),('cash_receivables','应收汇总'),('cash_list','现金账汇总'),('equipment_expenses','设备费用汇总'),('equipment_cost_queue','费用补正查阅'),('equipment_list','设备概览'),('hq_home','总部概览'),('operations_dashboard','跨店运营'),('finance_quarters','季度财务查阅'),('catalogue_list','治疗价格目录'),('staff_assistant','操作问答')],
 'FINANCE':[('payment_accounts','渠道账户'),('reconciliation_home','渠道对账'),('maintenance_list','维护工单与验收'),('daily_close_list','日结对账与交接'),('cash_receivables','应收与退款余额'),('cash_list','现金账与独立审核'),('equipment_expenses','设备费用逐笔核对'),('equipment_cost_queue','费用补正审核'),('equipment_list','设备台账查阅'),('finance_home','财务首页'),('finance_quarters','季度成本与核对'),('catalogue_list','治疗价格目录'),('corrections','更正审核'),('staff_assistant','操作问答')],
 'SYSADMIN':[('technical_home','技术首页'),('directory_home','基础资料目录'),('account_manage_list','账号与授权')],
 'PHARMACIST':[('prescription_review_queue','处方审核')],
 'NURSE':[('nursing_queue','护理工作台')],
}

for _role in ('DENTIST','MANAGER'):
    NAV[_role].insert(0,('clinical_authority_home','专业操作范围'))
NAV['DENTIST'].insert(0,('clinical_worklist','检查记录工作台'))
NAV['DENTIST'].insert(0,('clinical_documents','病历文书与待办'))
NAV['DENTIST'].insert(1,('clinical_doctor_lab_queue','加工验收工作台'))
NAV['PATIENT'].append(('portal_history','我的健康自述'))
NAV['PATIENT'].append(('portal_plans','我的治疗计划'))
NAV['PATIENT'].append(('portal_medical_authorizations','医疗授权与代理事项'))
NAV['FRONT_DESK'].insert(5,('clinical_next_list','后续就诊安排'))
NAV['MANAGER'].append(('branch_directory_maintain','门店公开资料'))
NAV['FRONT_DESK'].insert(6,('clinical_recalls','复诊随访与责任'))
NAV['FRONT_DESK'].insert(7,('clinical_labs','加工件送返协调'))
for _role in ('MANAGER','HQ'):NAV[_role].append(('clinical_coordination_summary','复诊与准备汇总'))
for _role in ('FRONT_DESK', 'MANAGER', 'FINANCE', 'HQ'):
    NAV[_role].append(('insurance_home', '医保资料与模拟待遇'))
for _role in ('DENTIST','FRONT_DESK','MANAGER','PATIENT'):
    NAV[_role].append(('clinical_referrals','跨店转诊'))

for _role in ('DENTIST','MANAGER'):NAV[_role].append(('profile_home','医师与门店画像'))
for _role in ('DENTIST','MANAGER','FRONT_DESK','FINANCE','HQ'):NAV[_role].append(('management_home','工作与经营分析'))

NAV['FRONT_DESK'].append(('profile_coordination','医师任职与原约协调'))
NAV['MANAGER'].append(('profile_coordination','接诊范围协调'))
for _role in ('FINANCE','HQ'):NAV[_role].append(('management_chain','全链经营汇总'))
NAV['MANAGER'].append(('clinic_module_admin', '能力启停审批'))
for _role in ('PHARMACIST', 'NURSE'):
    NAV[_role].append(('staff_assistant', '操作问答'))

# Organize only the links already available in the active workspace.
DESK_SECTIONS = (
    ('常用工作', ('frontdesk_home', 'doctor_home', 'manager_home', 'hq_home', 'finance_home', 'visits',
                 'visit_create', 'schedule_calendar', 'patients', 'operations_dashboard', 'finance_quarters',
                 'prescription_review_queue', 'dispensing_queue', 'nursing_queue', 'sterile_packs', 'technical_home')),
    ('排班与协调', ('availability_list', 'schedule_plans', 'waitlist', 'reception_list', 'resource_candidates',
                  'resource_coordination_list', 'front_coordination_list', 'coordination_task_list',
                  'clinical_next_list', 'clinical_recalls', 'clinical_labs', 'clinical_referrals', 'profile_coordination')),
    ('诊疗与档案', ('clinical_documents', 'clinical_worklist', 'clinical_doctor_lab_queue', 'clinical_authority_home',
                  'patient_relationships', 'patient_lookup', 'profile_home', 'corrections')),
    ('收支与对账', ('cash_receivables', 'cash_list', 'reconciliation_home', 'payment_accounts', 'daily_close_list',
                 'insurance_home', 'equipment_expenses', 'equipment_cost_queue', 'catalogue_list')),
    ('门店运营', ('branch_directory_maintain', 'service_content_home', 'resource_summary', 'resource_catalogue',
                'maintenance_list', 'equipment_list', 'stock_queue', 'clinical_coordination_summary',
                'management_home', 'management_chain', 'clinic_module_admin')),
)

BADGE_LABELS = {
    'visits': '今日候诊',
    'coordination_task_list': '待处理协调',
    'clinic_module_admin': '待独立复核',
    'prescription_review_queue': '待审方',
    'dispensing_queue': '待划价或发药',
    'nursing_queue': '在诊护理',
}


def _pharmacy_badges(user, clinic_id):
    from django.db.models import Exists, F, OuterRef, Q, Subquery, Sum
    from django.utils import timezone
    from clinical.dispensing import APPROVAL_LIFETIME, enabled as dispensing_enabled
    from clinical.pharmacy_models import PharmacyQuoteLine
    from clinical.prescription_access import active_duties, enabled as prescribing_enabled
    from clinical.prescription_models import PrescriptionVersion

    if not prescribing_enabled(clinic_id):
        return {}
    latest = PrescriptionVersion.objects.filter(prescription_id=OuterRef('prescription_id')).order_by('-number')
    current = PrescriptionVersion.objects.filter(
        prescription__visit__clinic_id=clinic_id, prescription__visit__patient__is_active=True,
        prescription__visit__status='CHECKED_IN', pk=Subquery(latest.values('pk')[:1]),
    ).exclude(prescription__prescriber=user)
    badges = {}
    if active_duties(user.pk, 'REVIEW').filter(clinic_id=clinic_id).exists():
        badges['prescription_review_queue'] = current.filter(decision__isnull=True).count()
    if dispensing_enabled(clinic_id) and active_duties(user.pk, 'DISPENSE').filter(clinic_id=clinic_id).exists():
        remaining = PharmacyQuoteLine.objects.filter(quote__approval_id=OuterRef('decision__pk')).annotate(
            issued=Sum('movements__quantity', filter=Q(movements__kind='ISSUE'), default=0),
        ).filter(issued__lt=F('ordered_quantity'))
        badges['dispensing_queue'] = current.filter(
            decision__action='APPROVED', decision__pharmacy_stop__isnull=True,
            decision__decided_at__gt=timezone.now() - APPROVAL_LIFETIME,
        ).filter(Q(decision__pharmacy_quote__isnull=True) | Exists(remaining)).count()
    return badges


def _clinic_badges(user, ctx):
    from django.utils import timezone
    from scheduling.models import Visit

    clinic_id = ctx.clinic_id
    if ctx.role == 'FRONT_DESK':
        from adc_core.rules import BUSINESS_TZ
        from coordination.models import CoordinationTask
        from coordination.task_rules import ACTIVE_STATES
        from scheduling.worklists import day_bounds, with_record_start

        start, end = day_bounds(timezone.localdate(timezone=BUSINESS_TZ))
        visits = Visit.objects.filter(clinic_id=clinic_id, patient__is_active=True, status='CHECKED_IN',
                                      attended_at__gte=start, attended_at__lt=end)
        tasks = CoordinationTask.objects.filter(slot__clinic_id=clinic_id, state__in=ACTIVE_STATES)
        return {
            'visits': with_record_start(visits).filter(record_started_at__isnull=True).count(),
            'coordination_task_list': tasks.count(),
        }
    if ctx.role == 'MANAGER':
        from registry.module_activation_models import ClinicModuleActivationRequest, ReviewState

        pending = ClinicModuleActivationRequest.objects.filter(clinic_id=clinic_id, state=ReviewState.PENDING)
        return {'clinic_module_admin': pending.exclude(requested_by=user).count()}
    if ctx.role == 'PHARMACIST':
        return _pharmacy_badges(user, clinic_id)

    from supplies.access import duties, enabled

    if enabled(clinic_id) and duties(user.pk).filter(clinic_id=clinic_id, kind='EXECUTE').exists():
        return {'nursing_queue': Visit.objects.filter(
            clinic_id=clinic_id, patient__is_active=True, status='CHECKED_IN',
        ).count()}
    return {}


def sidebar_badges(user, ctx):
    """Return counts for the currently selected clinic, without projecting records."""
    if (not user.is_authenticated or ctx is None or ctx.role not in CLINIC_ROLES or
            not ctx.clinic_id or ctx.user_id != user.pk or ctx.login_channel == 'PATIENT'):
        return {}
    current = WorkspaceContext.objects.filter(
        pk=ctx.pk, user_id=user.pk, role=ctx.role, clinic_id=ctx.clinic_id, revision=ctx.revision,
        clinic_id__in=authorized_clinics(user, ctx.role).values('pk'),
    )
    try:
        with transaction.atomic():
            if not current.exists():
                return {}
            badges = _clinic_badges(user, ctx)
            return badges if current.exists() else {}
    except DatabaseError:
        # A count is optional. Keep the savepoint and avoid logging query details.
        return {}


def _clinic_links(user, ctx, items):
    from clinical.dispensing import enabled as dispensing_enabled
    from clinical.prescription_access import active_duties
    from supplies.access import duties, enabled as stock_enabled

    clinic_id = ctx.clinic_id
    role = ctx.role
    if role == 'PHARMACIST':
        can_dispense = dispensing_enabled(clinic_id) and active_duties(user.pk, 'DISPENSE').filter(clinic_id=clinic_id).exists()
        if not active_duties(user.pk, 'REVIEW').filter(clinic_id=clinic_id).exists():
            items = [(route, label) for route, label in items if route != 'prescription_review_queue']
        if can_dispense:
            items = [('dispensing_queue', '划价与发药'), *items]
            if stock_enabled(clinic_id):
                items = [*items, ('stock_queue', '本店库存批次')]
    elif role == 'MANAGER' and stock_enabled(clinic_id):
        items = [*items, ('stock_queue', '本店库存批次')]
    elif role == 'NURSE':
        nursing = set(duties(user.pk).filter(clinic_id=clinic_id).values_list('kind', flat=True))
        if 'EXECUTE' not in nursing:
            items = [(route, label) for route, label in items if route != 'nursing_queue']
        if 'STERILITY' in nursing:
            items = [*items, ('sterile_packs', '无菌包核对')]
    return items


def desk_sections(items, links):
    remaining = {name: link for (name, _), link in zip(items, links)}
    sections = []
    for title, names in DESK_SECTIONS:
        entries = [remaining.pop(name) for name in names if name in remaining]
        if entries:
            sections.append({'title': title, 'links': entries})
    if remaining:
        sections.append({'title': '其他业务', 'links': list(remaining.values())})
    for index, section in enumerate(sections):
        section['expanded'] = index == 0 or any(link['active'] for link in section['links'])
    return sections

def navigation(request):
    from workspaces.middleware import MFA_SELF_ROUTES, PUBLIC, route_roles

    user=request.user;ctx=getattr(request,'workspace',None)
    page = getattr(getattr(request, 'resolver_match', None), 'url_name', None)
    role=ctx.role if ctx else '';clinic=ctx.clinic if ctx and ctx.clinic_id else None
    staff_shell = bool(user.is_authenticated and page and page not in PUBLIC | MFA_SELF_ROUTES
                       and role in ROLES and role != 'PATIENT' and valid_context(user, ctx))
    choose_clinic=role in CLINIC_ROLES and clinic is None
    items=[] if choose_clinic else NAV.get(role,[])
    if role in ('FRONT_DESK', 'MANAGER', 'FINANCE', 'HQ') and not choose_clinic:
        from insurance.policies import estimation_enabled
        if not estimation_enabled(ctx.clinic_id):
            items = [(route, label) for route, label in items if route != 'insurance_home']
    if staff_shell and clinic and role in ('MANAGER', 'PHARMACIST', 'NURSE'):
        items = _clinic_links(user, ctx, items)
    badges = sidebar_badges(user, ctx) if staff_shell and clinic else {}
    quick_links = [
        {'url': reverse(name), 'label': label}
        for name, label in [('patients', '查患者'), ('visits', '查就诊')]
        if staff_shell and not choose_clinic and role in route_roles(name, {})
    ]
    data={'can_front':has_role(user,'FRONT_DESK'),'can_manage':has_role(user,'MANAGER'),
      'is_dentist':has_role(user,'DENTIST'),'build_version':settings.ADC_VERSION,'adc_read_only':settings.ADC_READ_ONLY,
      'environment_label':settings.ADC_PUBLIC_ENVIRONMENT_LABEL,
      'can_finance':bindings(user).filter(role__in=['FINANCE','HQ'],scope_kind='CHAIN').exists(),
      'can_operations':role in ('MANAGER','HQ') and not choose_clinic,
      'can_correct':role in ('DENTIST','FINANCE'),'can_assist':role in ('FRONT_DESK','DENTIST','MANAGER','HQ','FINANCE'),
      'workspace_role':role,'workspace_label':ROLES.get(role,('选择工作身份',''))[0],
      'workspace_scope':clinic.name if clinic else ('请先选择诊所' if choose_clinic else {'DENTIST':'本人负责接诊','PATIENT':'本人资料','HQ':'全链授权汇总','FINANCE':'全链财务','SYSADMIN':'基础资料、账号与技术配置'}.get(role,'')),
      'workspace_can_switch_role':len(channel_roles(user,ctx) if ctx else available_roles(user)) > 1,
      'workspace_needs_clinic':choose_clinic,'workspace_has_clinics':role in CLINIC_ROLES,
      'workspace_token_value':token_for(ctx) if ctx else '',
      'workspace_revision':ctx.revision if ctx else 0,
      'workspace_home':reverse(ROLES[role][1]) if role in ROLES else reverse('select_role'),
      'workspace_nav':[{'url':reverse(n), 'label':label, 'active':page == n,
                        'badge':badges.get(n), 'badge_label':BADGE_LABELS.get(n)} for n,label in items],
      'base_template':'portal/base.html' if role=='PATIENT' else 'base.html',
      'staff_shell':staff_shell, 'staff_quick_links':quick_links}
    if page == 'doctor_home' and role == 'DENTIST':
        data['reports_enabled'] = workflows_available()
    elif page == 'frontdesk_home' and role == 'FRONT_DESK' and clinic:
        data['reports_enabled'] = workflows_available(clinic.pk)
    if staff_shell:
        data['workspace_nav_sections'] = desk_sections(items, data['workspace_nav'])
    if role=='PATIENT':
        from portal.policies import patient_access
        from django.core.exceptions import PermissionDenied
        if ctx.medical_proxy_id:
            from portal.medical_authority import selected_proxy
            from adc_core.rules import RuleError
            try:
                basis=selected_proxy(user)
                data.update(patient_subject=basis.proxy.patient.name,patient_delegated=True,patient_medical=True,
                    patient_capacity=basis.proxy.get_kind_display()+' · '+basis.proxy.clinic.public_contact['name'],workspace_scope='独立医疗授权')
                routes=[('portal_medical_authorizations','医疗事项'),('portal_subjects','选择就诊人'),('portal_plans','授权步骤')]
                if ctx.patient_grant_id:routes.extend([('portal_appointments','当前患者预约'),('waitlist','当前患者候补')])
                medical_active={
                    'portal_medical_authorizations':{'portal_medical_authorizations','portal_medical_proxy'},
                    'portal_subjects':{'portal_subjects'},
                    'portal_plans':{'portal_plans','portal_plan','portal_plan_decision','portal_consent'},
                    'portal_appointments':{'portal_appointments','portal_visit','portal_reschedule','portal_cancel'},
                    'waitlist':{'waitlist','wait_offer'},
                }
                data['workspace_nav']=[dict(url=reverse(n),label=label,active=page in medical_active.get(n,{n})) for n,label in routes]
                return data
            except (PermissionDenied,RuleError):return data
        try:
            access=patient_access(user)
            data.update(patient_subject=access.patient.name,patient_delegated=access.delegated,
                patient_capacity=(access.source.relationship.get_kind_display()+' · '+access.source.relationship.clinic.public_contact['name']) if access.delegated else '本人',
                workspace_scope='预约代办' if access.delegated else '本人资料')
            if access.delegated:
                data['workspace_nav']=[item for item in data['workspace_nav'] if item['url'] not in (reverse('clinical_referrals'),reverse('portal_history'),reverse('portal_plans'))]
                for item in data['workspace_nav']:
                    if item['label']=='我的预约与账单':item['label']='当前患者预约'
        except PermissionDenied:pass
    return data

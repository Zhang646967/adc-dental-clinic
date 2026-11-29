"""Two-person synthetic cash ledger. No payment gateway or automatic settlement."""
from datetime import date
from decimal import Decimal
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from accounts.models import UserAccount,RoleAssignment
from accounts.policies import lock_clinic_grant
from accounts.finance_access import lock_finance_write
from adc_core.commands import business_errors
from adc_core.proposals import proposal,read_proposal,workspace_binding
from adc_core.rules import RuleError
from adc_core.snapshots import reporting_snapshot
from care.audit import emit
from care.models import Invoice
from scheduling.models import Visit
from scheduling.coordination import lock_slots
from equipment.models import EquipmentAsset,EquipmentEvent
from equipment.policies import manager_clinic
from patients.models import Patient
from finance.advance_projection import receipt_application_cursor, receipt_available
from finance.cash_models import CashEntry
from finance.cash_selectors import advance_balance,cash_scope,cursor,invoice_balance,event_net,projected_balance
from finance.policies import money

REQUEST='adc.cash.request.v3'
REVIEW='adc.cash.review.v3'
ROLES=('FRONT_DESK','MANAGER')
SOURCES=('invoice','equipment','advance','advance_refund')

def _insurance_cursor(source_type,source_id):
    if source_type!='invoice':return [0,0,0]
    from insurance.settlement_projection import invoice_insurance_facts
    return invoice_insurance_facts(source_id)['cursor']

def _date(value):
    if type(value) is str:
        try:value=date.fromisoformat(value)
        except ValueError as exc:raise RuleError('日期无效。') from exc
    if type(value) is not date or value>timezone.localdate():raise RuleError('事实日期不能在未来。')
    return value

def _reason(value):
    if type(value) is not str or not 1<=len(value.strip())<=500:raise RuleError('请填写1至500字的核对说明。')
    return value.strip()

def _request_payload(data):
    keys={'source_type','source','clinic','version','cursor','insurance_cursor','kind','amount','occurred_on','reason','reversal','account','account_version','reference'}
    if set(data)!=keys or data['source_type'] not in SOURCES:
        raise RuleError('申请确认内容无效。')
    if any(type(data[k]) is not int or not 0<data[k]<2**63 for k in ('source','clinic')):
        raise RuleError('申请来源无效。')
    if data['source_type']=='invoice' and (type(data['version']) is not int or data['version']<=0):
        raise RuleError('账单版本无效。')
    if data['source_type']=='equipment' and data['version'] is not None and (type(data['version']) is not int or data['version']<=0):raise RuleError('设备来源版本无效。')
    if data['source_type']=='advance' and (data['version'] is not None or data['reversal'] is not None):
        raise RuleError('预收款申请来源无效。')
    if data['source_type']=='advance_refund' and (
            data['reversal']!=data['source'] or data['kind']!='REFUND' or
            type(data['version']) is not int or data['version']<=0):
        raise RuleError('原渠道退款来源无效。')
    if (type(data['cursor']) is not list or len(data['cursor']) not in (3,5,6) or
        any(type(v) is not int or v<0 for v in data['cursor'])):raise RuleError('历史校验无效。')
    if data['kind'] not in ('RECEIPT','REFUND','EQUIPMENT_EXPENSE','EXPENSE_REVERSAL'):
        raise RuleError('申请类型无效。')
    if type(data['amount']) is not str or len(data['amount'])>20:raise RuleError('金额无效。')
    if data['reversal'] is not None and (type(data['reversal']) is not int or data['reversal']<=0):
        raise RuleError('冲回来源无效。')
    if type(data['account']) is not int or data['account']<=0 or type(data['account_version']) is not int or data['account_version']<0:
        raise RuleError('渠道账户版本无效。')

def _request_scope(actor,source_type,clinic_id,lock=False):
    role='MANAGER' if source_type=='equipment' else 'FRONT_DESK'
    b=workspace_binding(actor,(role,))
    if b['clinic']!=clinic_id:raise PermissionDenied('来源不属于当前诊所。')
    if role=='MANAGER':manager_clinic(actor,lock=lock)
    elif lock:lock_clinic_grant(actor,clinic_id)
    else:
        from accounts.policies import require_clinic
        require_clinic(actor,clinic_id)

def _source(source_type,source_id,lock=False,*,clinic_id=None):
    if source_type=='invoice':
        initial=Invoice.objects.select_related('visit').get(pk=source_id)
        if lock:
            lock_slots([initial.visit.availability_slot_id])
            Visit.objects.select_for_update().get(pk=initial.visit_id)
            source=Invoice.objects.select_for_update().get(pk=source_id)
        else:source=initial
        rows=CashEntry.objects.filter(invoice_id=source.pk)
        return source,source.visit.clinic_id,rows,source.current_record_version_id
    if source_type=='equipment':
        initial=EquipmentEvent.objects.select_related('asset').get(pk=source_id)
        if lock:
            EquipmentAsset.objects.select_for_update().get(pk=initial.asset_id)
            source=EquipmentEvent.objects.select_for_update().get(pk=source_id)
        else:source=initial
        rows=CashEntry.objects.filter(equipment_event_id=source.pk)
        from equipment.costs import effective_cost
        source.effective_cost,version=effective_cost(source)
        return source,source.asset.clinic_id,rows,version
    if source_type=='advance':
        patients=Patient.objects.select_for_update() if lock else Patient.objects
        source=patients.get(pk=source_id)
        return source,clinic_id,CashEntry.objects.filter(clinic_id=clinic_id,advance_patient=source),None
    if source_type=='advance_refund':
        receipts=CashEntry.objects.select_related('clinic','advance_patient').filter(
            advance_patient__isnull=False,kind='RECEIPT',state='POSTED')
        source=receipts.get(pk=source_id)
        if lock:
            Patient.objects.select_for_update().get(pk=source.advance_patient_id)
            source=receipts.select_for_update(of=('self',)).get(pk=source_id)
        from finance.cash_evidence_services import effective
        source.refund_evidence=effective(source.pk)
        rows=CashEntry.objects.filter(Q(pk=source.pk) | Q(reversal_of=source,kind='REFUND',advance_patient__isnull=False))
        return source,source.clinic_id,rows,source.refund_evidence.pk if source.refund_evidence else None
    raise RuleError('来源类型无效。')

def _require_advance_patient(patient,clinic_id):
    if not patient.is_active:
        raise RuleError('患者档案已停用，请核对当前资料。')
    if patient.created_in_clinic_id!=clinic_id and not Visit.objects.filter(clinic_id=clinic_id,patient=patient).exists():
        raise RuleError('患者不在当前门店的办理范围。')

def advance_context(actor,patient_id):
    clinic=workspace_binding(actor,('FRONT_DESK',))['clinic']
    _request_scope(actor,'advance',clinic)
    source,clinic,rows,version=_source('advance',patient_id,clinic_id=clinic)
    _require_advance_patient(source,clinic)
    return source,clinic,rows,version

def advance_refund_context(actor,receipt_id):
    clinic=workspace_binding(actor,('FRONT_DESK',))['clinic']
    cash_scope(actor,detail=True).get(pk=receipt_id,clinic_id=clinic,advance_patient__isnull=False,kind='RECEIPT')
    source,clinic,rows,version=_source('advance_refund',receipt_id)
    _request_scope(actor,'advance_refund',clinic)
    _require_advance_patient(source.advance_patient,clinic)
    return source,clinic,rows,version

def _balance(source_type,source,rows):
    if source_type in ('advance','advance_refund'):return advance_balance(rows)
    if source_type=='invoice':return invoice_balance(source)
    return dict(known_cost=source.effective_cost,net_equipment_expense=event_net(source.pk))

def _history_cursor(source_type,source,rows):
    stamp=cursor(rows,source.pk if source_type=='invoice' else None)
    if source_type=='advance_refund':stamp.extend(receipt_application_cursor(source.pk))
    return stamp

def _validate(source_type,source,rows,kind,amount,occurred_on,reversal=None,request_id=None,*,clinic_id=None):
    if amount<=0:raise RuleError('记账金额必须大于零。')
    if source_type=='advance':
        _require_advance_patient(source,clinic_id)
        if kind!='RECEIPT' or reversal is not None:
            raise RuleError('此入口仅登记患者预收款。')
        return
    if source_type=='advance_refund':
        _require_advance_patient(source.advance_patient,clinic_id)
        if kind!='REFUND' or reversal is None or reversal.pk!=source.pk or clinic_id!=source.clinic_id or not source.clinic.is_active:
            raise RuleError('请选择本店仍可办理的原预收款。')
        if occurred_on<source.occurred_on:
            raise RuleError('退款事实日期不能早于原预收。')
        if amount>receipt_available(source):
            raise RuleError('退款金额超过本笔预收可用额，请核对已有退款及抵扣。')
        return
    if source_type=='invoice':
        from insurance.settlement_projection import require_cash_ready
        require_cash_ready(source.pk)
        if source.current_record_version.state!='PUBLISHED':raise RuleError('只能针对已发布结算单核对。')
        first=timezone.localtime(source.first_issued_at).date()
        if occurred_on<first:raise RuleError('事实日期不能早于开单日期。')
        b=invoice_balance(source)
        if kind not in ('RECEIPT','REFUND'):raise RuleError('结算单类型无效。')
        if kind=='REFUND' and amount>b['net_received']:raise RuleError('退款或冲回不能超过已核实净收款。')
        if kind=='RECEIPT' and reversal is None and amount>b['remaining']:raise RuleError('收款不能超过当前待收金额。')
    else:
        from equipment.costs import effective_cost
        cost,_=effective_cost(source)
        if source.kind not in ('REGISTER','SERVICE') or cost is None or cost<=0:
            raise RuleError('该设备事件尚无大于零的已登记费用。')
        if occurred_on<source.performed_on:raise RuleError('费用事实日期不能早于设备事件。')
        if source.cost_amendments.filter(state='PENDING').exists():raise RuleError('该事件有待审核费用更正，请先完成独立费用核对。')
        if kind not in ('EQUIPMENT_EXPENSE','EXPENSE_REVERSAL'):raise RuleError('设备费用类型无效。')
        net=event_net(source.pk)
        if kind=='EQUIPMENT_EXPENSE' and (amount!=cost or net!=0):
            raise RuleError('本次应核对整笔事件费用，且尚未有效记账。')
        if kind=='EXPENSE_REVERSAL' and amount>net:raise RuleError('冲回不能超过已记账设备费用。')
    if reversal is not None:
        opposite={'RECEIPT':'REFUND','REFUND':'RECEIPT','EQUIPMENT_EXPENSE':'EXPENSE_REVERSAL'}
        if (reversal.state!='POSTED' or reversal.reversal_of_id is not None or
                kind!=opposite.get(reversal.kind) or amount!=reversal.amount):
            raise RuleError('仅可对正常已记账条目按原金额申请一次冲回。')
        if reversal.reversal_requests.exclude(pk=request_id).filter(state__in=['PENDING','POSTED']).exists():
            raise RuleError('该条目已有待审核或已记账冲回。')
        if occurred_on<reversal.occurred_on:raise RuleError('冲回日期不能早于原条目。')

def prepare_cash(*,actor,source_type,source_id,kind,amount=None,occurred_on,reason,reversal_id=None,payment_account_id=None,reference=None):
    with reporting_snapshot():
        if source_type=='advance':
            source,clinic,rows,version=advance_context(actor,source_id)
        elif source_type=='advance_refund':
            source,clinic,rows,version=advance_refund_context(actor,source_id)
        else:
            source,clinic,rows,version=_source(source_type,source_id)
            _request_scope(actor,source_type,clinic)
        reversal=None
        if source_type=='advance_refund':
            reversal=source
            reversal_id=source.pk
            if not source.refund_evidence:
                raise RuleError('请先核对原收款的渠道凭据。')
            if payment_account_id is None:
                payment_account_id=source.refund_evidence.account_id
        elif reversal_id is not None:
            reversal=cash_scope(actor,detail=True).get(pk=reversal_id)
            if reversal.source_type!=source_type or reversal.source_id!=source_id:
                raise RuleError('冲回来源不匹配。')
            kind={'RECEIPT':'REFUND','REFUND':'RECEIPT','EQUIPMENT_EXPENSE':'EXPENSE_REVERSAL'}.get(reversal.kind)
            amount=reversal.amount
        amount=money(source.effective_cost if source_type=='equipment' and reversal is None else amount)
        day=_date(occurred_on);reason=_reason(reason)
        _validate(source_type,source,rows,kind,amount,day,reversal,clinic_id=clinic)
        from finance.cash_evidence_services import checked_account,check_receipt_reference,check_refund_reference
        account,reference=checked_account(payment_account_id,clinic,reference)
        if kind=='RECEIPT':check_receipt_reference(account,reference,advance=source_type=='advance')
        _refund_channel(source_type,source,account)
        check_refund_reference(account,reference,advance_refund=source_type=='advance_refund')
        if source_type=='equipment' and reversal is None and rows.filter(state='PENDING',kind=kind).exists():
            raise RuleError('该设备费用已有待审核申请。')
        data=dict(source_type=source_type,source=source_id,clinic=clinic,version=version,
            cursor=_history_cursor(source_type,source,rows),
            insurance_cursor=_insurance_cursor(source_type,source_id),
            kind=kind,amount=str(amount),occurred_on=day.isoformat(),reason=reason,reversal=reversal_id,
            account=account.pk,account_version=account.lock_version,reference=reference)
        balance=_balance(source_type,source,rows)
        return dict(source=source,source_type=source_type,kind=kind,amount=amount,occurred_on=day,reason=reason,balance=balance,account=account,reference=reference,
            projected=projected_balance(balance,kind,amount),
            proposal_token=proposal(actor,REQUEST,ROLES,data))

@business_errors
@transaction.atomic
def confirm_cash_request(*,actor,proposal_token,confirmed,expected_source_type=None,expected_source_id=None,expected_reversal_id=None):
    if confirmed is not True:raise RuleError('请明确确认这份待审核申请。')
    payload=read_proposal(actor,REQUEST,ROLES,proposal_token);data=payload['data']
    _request_payload(data)
    if expected_source_type is not None and (data.get('source_type')!=expected_source_type or data.get('source')!=expected_source_id or data.get('reversal')!=expected_reversal_id):
        raise RuleError('确认内容不属于当前来源，请重新预览。')
    _request_scope(actor,data['source_type'],data['clinic'],lock=True)
    from finance.daily_facts import lock_day
    lock_day(data['clinic'],_date(data['occurred_on']))
    prior=CashEntry.objects.filter(operation_id=payload['operation'],prepared_by_id=actor.pk,clinic_id=data['clinic']).first()
    if prior:return prior,True
    source,clinic,rows,version=_source(data['source_type'],data['source'],lock=True,clinic_id=data['clinic'])
    if _insurance_cursor(data['source_type'],source.pk)!=data['insurance_cursor']:
        raise RuleError('医保结算进度已变化，请重新核对患者实际责任和收退款金额。')
    if clinic!=data['clinic'] or version!=data['version'] or _history_cursor(data['source_type'],source,rows)!=data['cursor']:
        raise RuleError('来源账单或记账申请已变化，请重新预览。')
    reversal=rows.get(pk=data['reversal']) if data['reversal'] else None
    amount=money(data['amount']);day=_date(data['occurred_on'])
    _validate(data['source_type'],source,rows,data['kind'],amount,day,reversal,clinic_id=clinic)
    from finance.cash_evidence_services import checked_account,check_receipt_reference,create_initial
    account,reference=checked_account(data['account'],clinic,data['reference'],lock=True)
    if account.lock_version!=data['account_version']:raise RuleError('渠道账户已变化，请重新预览。')
    _refund_channel(data['source_type'],source,account)
    if data['kind']=='RECEIPT':check_receipt_reference(account,reference,advance=data['source_type']=='advance')
    if data['source_type']=='equipment' and not reversal and rows.filter(state='PENDING',kind=data['kind']).exists():
        raise RuleError('该设备费用已有待审核申请。')
    if data['source_type']=='invoice':
        fields=dict(invoice=source,based_record_version_id=version)
    elif data['source_type']=='advance':
        fields=dict(advance_patient=source)
    elif data['source_type']=='advance_refund':
        fields=dict(advance_patient=source.advance_patient)
    else:
        fields=dict(equipment_event=source,equipment_cost_amendment_id=reversal.equipment_cost_amendment_id if reversal else version)
    entry=CashEntry.objects.create(operation_id=payload['operation'],clinic_id=clinic,kind=data['kind'],amount=amount,
        occurred_on=day,reason=_reason(data['reason']),reversal_of=reversal,prepared_by=actor,**fields)
    create_initial(entry=entry,account_id=account.pk,reference=reference,actor=actor)
    emit(actor,'CASH_REQUESTED',entry,summary={'kind':entry.kind,'source_type':data['source_type']})
    return entry,False

def prepare_review(*,actor,entry_id,decision,reason):
    with reporting_snapshot():
        workspace_binding(actor,('FINANCE',))
        entry=cash_scope(actor,detail=True).get(pk=entry_id)
        if entry.prepared_by_id==actor.pk:raise RuleError('申请人与审核人必须为不同账号。')
        if entry.state!='PENDING':raise RuleError('该条目已经处理。')
        if decision not in ('approve','reject'):raise RuleError('审核决定无效。')
        source_type,source_id=entry.source_type,entry.source_id
        source,clinic,rows,version=_source(source_type,source_id,clinic_id=entry.clinic_id)
        if decision=='approve':
            blocker=approval_blocker(entry,source_type,source,rows)
            if blocker:raise RuleError(blocker)
        data=dict(entry=entry.pk,entry_version=entry.lock_version,source_type=source_type,source=source_id,
            insurance_cursor=_insurance_cursor(source_type,source_id),
            version=version,cursor=_history_cursor(source_type,source,rows),decision=decision,reason=_reason(reason))
        balance=_balance(source_type,source,rows)
        evidence=entry.evidence_versions.select_related('account').filter(initial=True).first() if entry.advance_patient_id else None
        return dict(entry=entry,source=source,source_type=source_type,balance=balance,
            evidence=evidence,projected=projected_balance(balance,entry.kind,entry.amount,decision),decision=decision,reason=reason,
            proposal_token=proposal(actor,REVIEW,('FINANCE',),data))

def approval_blocker(entry,source_type=None,source=None,rows=None):
    """Read-only triage; final posting still rechecks the locked facts and grants."""
    if entry.state!='PENDING':return '该条目已经处理。'
    source_type=source_type or entry.source_type
    if source is None:source,clinic,rows,version=_source(source_type,entry.source_id,clinic_id=entry.clinic_id)
    if source_type=='equipment':
        from equipment.costs import effective_cost
        if not entry.reversal_of_id and effective_cost(source)[1]!=entry.equipment_cost_amendment_id:
            return '设备费用依据已更正，请拒绝旧申请并重新核对。'
    if source_type=='invoice' and source.current_record_version_id!=entry.based_record_version_id:
        return '账单已更正，请拒绝旧申请并重新核对。'
    if (not UserAccount.objects.filter(pk=entry.prepared_by_id,is_active=True).exists() or
        not RoleAssignment.objects.filter(user_id=entry.prepared_by_id,is_active=True,
            role='MANAGER' if entry.equipment_event_id else 'FRONT_DESK',scope_kind='CLINIC',clinic_id=entry.clinic_id).exists()):
        return '原申请人授权已失效，请拒绝申请。'
    try:_validate_review(entry,source_type,source,rows)
    except RuleError as exc:return str(exc)
    return ''

def _refund_channel(source_type,source,account):
    if source_type=='advance_refund' and (
            source.refund_evidence is None or account.pk!=source.refund_evidence.account_id):
        raise RuleError('退款须使用原预收款当前核实的渠道账户。')

def _validate_review(entry,source_type,source,rows,*,lock=False):
    _validate(source_type,source,rows,entry.kind,entry.amount,entry.occurred_on,entry.reversal_of,entry.pk,clinic_id=entry.clinic_id)
    if entry.advance_patient_id:
        evidence=entry.evidence_versions.filter(initial=True,state='PENDING').first()
        if evidence is None:raise RuleError('原始预收凭据缺失，请拒绝申请并核对。')
        if entry.is_advance_refund:
            from finance.cash_evidence_services import checked_account,check_refund_reference
            account,reference=checked_account(evidence.account_id,entry.clinic_id,evidence.reference,lock=lock)
            _refund_channel(source_type,source,account)
            check_refund_reference(account,reference,advance_refund=True,exclude_entry=entry.pk)

@business_errors
@transaction.atomic
def confirm_cash_review(*,actor,proposal_token,confirmed,expected_entry_id=None):
    if confirmed is not True:raise RuleError('请明确确认独立审核决定。')
    payload=read_proposal(actor,REVIEW,('FINANCE',),proposal_token);data=payload['data']
    if (set(data)!={'entry','entry_version','source_type','source','version','cursor','insurance_cursor','decision','reason'} or
        data.get('decision') not in ('approve','reject') or
        type(data.get('entry')) is not int or data['entry']<=0 or
        type(data.get('entry_version')) is not int or data['entry_version']<0 or
        data.get('source_type') not in SOURCES or
        type(data.get('source')) is not int or data['source']<=0):
        raise RuleError('审核确认内容无效。')
    if expected_entry_id is not None and data.get('entry')!=expected_entry_id:
        raise RuleError('确认内容不属于当前申请。')
    preview=CashEntry.objects.get(pk=data['entry'])
    users={u.pk:u for u in UserAccount.objects.select_for_update().filter(pk__in=[actor.pk,preview.prepared_by_id]).order_by('pk')}
    lock_finance_write(actor)
    from finance.daily_facts import lock_day
    lock_day(preview.clinic_id,preview.occurred_on)
    source,clinic,rows,version=_source(data['source_type'],data['source'],lock=True,clinic_id=preview.clinic_id)
    entry=CashEntry.objects.select_for_update().get(pk=data['entry'],clinic_id=clinic)
    if entry.source_type!=data['source_type'] or entry.source_id!=data['source']:
        raise RuleError('审核来源不匹配。')
    if entry.prepared_by_id==actor.pk:raise RuleError('申请人与审核人必须为不同账号。')
    target='POSTED' if data['decision']=='approve' else 'REJECTED'
    operation=payload['operation'];reason=_reason(data['reason'])
    if entry.state!='PENDING':
        if (entry.review_operation_id==operation and entry.reviewed_by_id==actor.pk
                and entry.state==target and entry.review_reason==reason):
            return entry,True
        raise RuleError('该条目已有其他审核结果。')
    if entry.lock_version!=data['entry_version']:raise RuleError('申请状态已变化。')
    if target=='POSTED':
        if _insurance_cursor(data['source_type'],source.pk)!=data['insurance_cursor']:
            raise RuleError('医保结算进度已变化，请重新核对患者责任再确认收付。')
        grant=RoleAssignment.objects.select_for_update().filter(user_id=entry.prepared_by_id,is_active=True,
            role='MANAGER' if entry.equipment_event_id else 'FRONT_DESK',scope_kind='CLINIC',clinic_id=clinic).first()
        if not users[entry.prepared_by_id].is_active or not grant:raise RuleError('原申请人授权已失效，请拒绝申请。')
        based=entry.based_record_version_id if data['source_type']=='invoice' else entry.equipment_cost_amendment_id
        if ((not entry.is_advance_refund and version!=based) or version!=data['version']
                or _history_cursor(data['source_type'],source,rows)!=data['cursor']):
            raise RuleError('来源账单或记账状态已变化，请重新核对。')
        _validate_review(entry,data['source_type'],source,rows,lock=True)
    entry.state=target;entry.lock_version=1;entry.reviewed_by=actor;entry.reviewed_at=timezone.now();entry.review_reason=reason
    entry.review_operation_id=operation
    entry.save(update_fields=['state','lock_version','reviewed_by','reviewed_at','review_reason','review_operation_id'])
    from finance.cash_evidence_services import review_initial
    review_initial(entry=entry,actor=actor)
    emit(actor,'CASH_POSTED' if target=='POSTED' else 'CASH_REJECTED',entry,
        summary={'kind':entry.kind,'request_id':entry.pk})
    return entry,False

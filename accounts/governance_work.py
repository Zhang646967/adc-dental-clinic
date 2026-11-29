"""Count unfinished work without projecting any patient or account fields."""
from django.db.models import Exists, F, OuterRef, Q, Sum
from django.utils import timezone

from accounts.models import RoleAssignment
from clinical.archive_models import ArchiveAmendment, ArchiveSubmission
from clinical.copy_models import RecordCopyRequest
from clinical.examination_access import current_duties as current_examination_duties
from clinical.examination_models import ExaminationDuty, ExaminationEvent, ExaminationReport
from clinical.pharmacy_models import DispenseMovement, PharmacyQuoteLine
from clinical.prescription_models import PrescriptionDuty, PrescriptionVersion
from finance.advance_models import AdvanceAllocation, AdvanceAllocationReversal
from finance.cash_models import CashEntry
from scheduling.models import Visit
from supplies.models import NursingDuty


WORK_LABELS = {
    'visits': '预约或在诊', 'waitlist': '候补', 'corrections': '更正',
    'prescription': '待审处方', 'dispensing': '待调配或发药', 'nursing': '护理在诊待办',
    'examination': '待审检查报告', 'archive': '待审病历归档或补正', 'copy': '待办病历副本',
    'advance_funds': '待复核预收抵扣或退款',
}


def work_summary(counts):
    return '、'.join(f'{WORK_LABELS[key]} {count} 项' for key, count in counts.items())


def _clinics(grants, role):
    return grants.filter(role=role, scope_kind='CLINIC', clinic__is_active=True).values('clinic_id')


def _duties(model, target, kind, clinics, now):
    return model.objects.filter(user=target, kind=kind, clinic_id__in=clinics,
        revoked_at__isnull=True, valid_from__lte=now, valid_until__gt=now).values('clinic_id')


def _prescription_work(target, grants, role, now):
    from registry.module_activation import module_enabled_clinic_ids

    pharmacy_clinics = _clinics(grants, 'PHARMACIST')
    review = _duties(PrescriptionDuty, target, 'REVIEW', pharmacy_clinics, now)
    dispense = _duties(PrescriptionDuty, target, 'DISPENSE', pharmacy_clinics, now)
    doctor_work = role in (None, 'DENTIST')
    latest = PrescriptionVersion.objects.filter(prescription_id=OuterRef('prescription_id'), number__gt=OuterRef('number'))
    versions = PrescriptionVersion.objects.filter(prescription__visit__status='CHECKED_IN').filter(~Exists(latest))
    review_scope = Q(prescription__visit__clinic_id__in=review) & ~Q(prescription__prescriber=target)
    if doctor_work:
        review_scope |= Q(prescription__prescriber=target)
    pending_review = versions.filter(review_scope, decision__isnull=True)

    lines = PharmacyQuoteLine.objects.filter(quote__approval_id=OuterRef('decision__pk'))
    unissued = lines.annotate(issued=Sum('movements__quantity',
        filter=Q(movements__kind=DispenseMovement.Kind.ISSUE), default=0)).filter(issued__lt=F('ordered_quantity'))
    dispense_scope = Q(prescription__visit__clinic_id__in=dispense) & ~Q(prescription__prescriber=target)
    if role == 'PHARMACIST':
        dispense_scope |= Q(decision__pharmacy_quote__prepared_by=target,
                            prescription__visit__clinic_id__in=pharmacy_clinics)
    if doctor_work:
        dispense_scope |= Q(prescription__prescriber=target)
    if role is None:
        dispense_scope |= Q(decision__pharmacy_quote__prepared_by=target)
    available = Q(decision__pharmacy_quote__isnull=False) | Q(
        prescription__visit__clinic_id__in=module_enabled_clinic_ids('DISPENSING'))
    pending_dispense = versions.filter(dispense_scope, available, decision__action='APPROVED',
                                       decision__pharmacy_stop__isnull=True)
    return pending_review.count(), pending_dispense.filter(~Exists(lines) | Exists(unissued)).count()


def _examination_work(target, now):
    from clinical.models import ClinicalReviewerAppointment

    assigned = current_examination_duties(ExaminationDuty.objects.filter(
        user=target, kind='REVIEW', project_id=OuterRef('order__project_id')))
    appointed = ClinicalReviewerAppointment.objects.filter(user=target, is_active=True,
        valid_from__lte=now, valid_until__gt=now, clinic_id=OuterRef('order__source_record__encounter__visit__clinic_id'))
    events = ExaminationEvent.objects.filter(report_id=OuterRef('pk'))
    submissions = events.filter(action='SUBMIT')
    responsible = Q(order__requested_by=target) | Exists(submissions.filter(actor=target)) | (Exists(assigned) & Exists(appointed))
    return ExaminationReport.objects.filter(responsible, Exists(submissions),
        ~Exists(events.filter(action__in=('APPROVE', 'RETURN')))).count()


def _archive_work(target):
    reviewer = Q(assigned_reviewer__user=target)
    submissions = ArchiveSubmission.objects.filter(reviewer | Q(submitted_by=target), state='PENDING')
    amendments = ArchiveAmendment.objects.filter(reviewer | Q(requested_by=target), state='PENDING')
    return submissions.count() + amendments.count()


def _copy_work(target, grants, role):
    scope = Q(pk__in=[])
    if role in (None, 'DENTIST'):
        scope |= Q(assigned_reviewer__user=target, state='REVIEW')
    if role in (None, 'FRONT_DESK'):
        verification = grants.filter(role='FRONT_DESK', scope_kind='CLINIC', clinic__is_active=True,
                                     can_verify_record_copies=True).values('clinic_id')
        scope |= Q(clinic_id__in=verification, state='PENDING') & ~Q(recipient=target)
        created = Q(created_by=target)
        if role == 'FRONT_DESK':
            created &= Q(clinic_id__in=_clinics(grants, 'FRONT_DESK')) & ~Q(recipient=target)
        scope |= created
    if role is None:
        scope |= Q(recipient=target)
    return RecordCopyRequest.objects.filter(scope, state__in=('PENDING', 'NEED_INFO', 'REVIEW')).count()


def _advance_work(target, grants, role):
    all_clinics = role in (None, 'FINANCE') and grants.filter(role='FINANCE', scope_kind='CHAIN').exists()
    frontdesk = _clinics(grants, 'FRONT_DESK')

    def pending(model, clinic_field, **filters):
        rows = model.objects.filter(state='PENDING', **filters)
        if all_clinics:
            return (rows.exclude(prepared_by=target) if role == 'FINANCE' else rows).count()
        if role == 'FRONT_DESK':
            rows = rows.filter(**{clinic_field + '__in': frontdesk})
        return rows.filter(prepared_by=target).count()

    return (pending(AdvanceAllocation, 'receipt__clinic_id')
            + pending(AdvanceAllocationReversal, 'line__allocation__receipt__clinic_id')
            + pending(CashEntry, 'clinic_id', advance_patient__isnull=False, kind='REFUND'))


def outstanding_work(target, *, grant=None):
    role = grant.role if grant else None
    grants = RoleAssignment.objects.filter(user=target, is_active=True)
    if grant:
        grants = grants.filter(pk=grant.pk)
    now = timezone.now()
    result = {}
    if role in (None, 'DENTIST', 'PHARMACIST'):
        result['prescription'], result['dispensing'] = _prescription_work(target, grants, role, now)
    if role in (None, 'NURSE'):
        nursing = _duties(NursingDuty, target, 'EXECUTE', _clinics(grants, 'NURSE'), now)
        # NursingExecution is an immutable fact, not an assignment with a completion flag.
        # The existing clinical nursing queue closes with the visit.
        result['nursing'] = Visit.objects.filter(clinic_id__in=nursing,
                                                status='CHECKED_IN', patient__is_active=True).count()
    if role in (None, 'DENTIST'):
        result['examination'] = _examination_work(target, now)
        result['archive'] = _archive_work(target)
    if role in (None, 'DENTIST', 'FRONT_DESK'):
        result['copy'] = _copy_work(target, grants, role)
    if role in (None, 'FRONT_DESK', 'FINANCE'):
        result['advance_funds'] = _advance_work(target, grants, role)
    return result

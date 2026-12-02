"""Patient safety projection for an already-authorized clinical visit page."""
from django.core.exceptions import PermissionDenied
from django.db.models import Exists, Q
from django.http import Http404
from django.urls import reverse
from django.utils import timezone

from clinical.authority import require_visit_authority
from clinical.encounter_models import ClinicalRecordVersion
from clinical.examination_access import workflows_available
from clinical.plan_models import PerformedProcedure
from clinical.prescription_access import pharmacist, prescriber
from clinical.prescription_models import Prescription, PrescriptionVersion
from patients.selectors import has_active_same_name_in_clinic
from scheduling.models import Visit
from workspaces.middleware import route_roles


STEPS = ('到诊', '检查病历', '方案／同意', '处方／治疗', '结诊归档')
CLINICAL_ROLES = ('DENTIST', 'PHARMACIST', 'NURSE')
CARE_PAGES = ('care_workspace', 'care_complete')
SOURCES = {
    'clinical_encounter', 'clinical_document', 'clinical_plans', 'clinical_plan_detail',
    'clinical_consent', 'clinical_actual', 'clinical_archive', 'clinical_examination_visit',
    'clinical_examination', 'prescription_visit', 'prescription_detail',
    'dispensing_detail', 'nursing_detail', *CARE_PAGES,
}


def _allowed(authorize, *args, **kwargs):
    try:
        authorize(*args, **kwargs)
    except (PermissionDenied, Http404):
        return False
    return True


def _allergy(visit):
    patient = visit.patient
    snapshot = visit.record_versions.filter(
        Q(state='DRAFT', correction_request__isnull=True) | Q(current_invoice__visit_id=visit.pk),
    ).order_by('-revision_no').values_list('allergy_review_snapshot', flat=True).first() or {}
    reviewed = bool(snapshot.get('reviewed_at') and snapshot.get('status') == patient.allergy_status
                    and snapshot.get('information_version') == patient.allergy_info_version
                    and patient.allergy_status in ('KNOWN', 'NO_KNOWN'))
    badges = []
    if patient.allergy_status == 'KNOWN':
        names = list(patient.allergy_links.filter(is_active=True).order_by('allergy__name', 'allergy_id')
                     .values_list('allergy__name', flat=True))
        label = '已知过敏'
        if names:
            label += '：' + '、'.join(names[:3])
        if len(names) > 3:
            label += f' 等 {len(names)} 项'
        badges.append(('danger', label, '、'.join(names) if len(names) > 3 else ''))
    if not reviewed:
        badges.append(('warn', '尚未复核过敏史', ''))
    elif patient.allergy_status == 'NO_KNOWN':
        badges.append(('ok', '已核对无已知过敏', ''))
    return badges


def _phase(visit, role, *, assigned):
    if visit.status in ('COMPLETED', 'CLOSED_NO_TREATMENT'):
        return 5
    if visit.status != 'CHECKED_IN':
        # Cancelled, missed and replaced visits have no active clinical stage.
        return 1 if visit.status == 'SCHEDULED' else None
    if role == 'PHARMACIST':
        # The approved source page already verified this visit's prescription.
        return 4
    if role == 'NURSE':
        return 4 if visit.nursing_executions.exclude(kind='ESCALATE').exists() else None
    if not assigned:
        return None
    recorded = ClinicalRecordVersion.objects.filter(encounter__visit=visit)
    performed = PerformedProcedure.objects.filter(encounter__visit=visit, state='ACTIVE')
    from care.models import TreatmentRecord
    treatments = TreatmentRecord.objects.filter(record_version__visit=visit, record_version__state='DRAFT',
                                                 confirmed_at__isnull=False)
    flags = Visit.objects.filter(pk=visit.pk).annotate(
        has_care=Exists(performed) | Exists(treatments) | Exists(Prescription.objects.filter(visit=visit)),
        has_record=Exists(recorded),
    ).values('has_care', 'has_record').get()
    return 4 if flags['has_care'] else 3 if flags['has_record'] else 2


def _dentist_destinations(actor, visit, source):
    if actor.dentist_id != visit.dentist_id:
        # Independent reviewers retain their original order/archive page only.
        return []
    strict_read = _allowed(require_visit_authority, actor, visit, 'READ', always=True)
    pages = []
    if strict_read:
        pages.extend([
            ('clinical_encounter', '检查记录', visit.pk, ()),
            ('clinical_document', '病历文书', visit.pk, ()),
            ('clinical_plans', '方案与同意', visit.pk, ('clinical_plan_detail', 'clinical_consent')),
        ])
        if workflows_available(visit.clinic_id):
            pages.append(('clinical_examination_visit', '检查报告', visit.pk, ('clinical_examination',)))
        if _allowed(prescriber, actor, visit):
            pages.append(('prescription_visit', '处方', visit.pk, ('prescription_detail',)))
    if strict_read or source in CARE_PAGES:
        pages.append(('care_workspace', '接诊治疗', visit.pk, ('clinical_actual',)))
        pages.append(('care_complete', '接诊核对', visit.pk, ()))
    if strict_read:
        pages.append(('clinical_archive', '病历归档', visit.pk, ()))
    return pages


def _pharmacist_destinations(actor, visit):
    from clinical.dispensing import dispenser
    from clinical.dispensing_views import _approved_versions

    case = Prescription.objects.filter(visit=visit).exclude(prescriber=actor).values_list('pk', flat=True).first()
    if case is None:
        return []
    pages = []
    if _allowed(pharmacist, actor, visit.clinic_id) and PrescriptionVersion.objects.filter(prescription_id=case).exists():
        pages.append(('prescription_detail', '处方审核', case, ()))
    if (_allowed(dispenser, actor, visit.clinic_id)
            and _approved_versions(actor, visit.clinic_id).filter(prescription_id=case).exists()):
        pages.append(('dispensing_detail', '调配与发药', case, ()))
    return pages


def _destinations(actor, visit, role, source):
    if role == 'DENTIST':
        return _dentist_destinations(actor, visit, source)
    if role == 'PHARMACIST':
        return _pharmacist_destinations(actor, visit)
    from supplies.access import nurse
    from supplies.models import NursingDuty

    if _allowed(nurse, actor, visit.clinic_id, NursingDuty.Kind.EXECUTE):
        return [('nursing_detail', '护理执行', visit.pk, ())]
    return []


def _age(birth_date):
    today = timezone.localdate()
    if birth_date is None or birth_date > today:
        return None
    return today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))


def patient_safety_banner(request, visit):
    """Project only this visit; callers must complete the host view's read check first."""
    actor = getattr(request, 'user', None)
    ctx = getattr(request, 'workspace', None)
    match = getattr(request, 'resolver_match', None)
    source = match.url_name if match else None
    if (not isinstance(visit, Visit) or not actor or not actor.is_authenticated or not ctx
            or ctx.user_id != actor.pk or ctx.role not in CLINICAL_ROLES or source not in SOURCES
            or ctx.role not in route_roles(source, match.kwargs)):
        return None
    if ctx.role in ('PHARMACIST', 'NURSE') and ctx.clinic_id != visit.clinic_id:
        return None

    phase = _phase(visit, ctx.role, assigned=actor.dentist_id == visit.dentist_id)
    return {
        'name': visit.patient.name,
        'number_tail': visit.patient.patient_no[-8:],
        'age': _age(visit.patient.date_of_birth),
        'same_name': has_active_same_name_in_clinic(visit.patient, visit.clinic_id),
        'allergy_badges': _allergy(visit),
        'visit_status': visit.get_status_display(),
        'steps': [(number, title, number == phase) for number, title in enumerate(STEPS, 1)],
        'tabs': [dict(url=reverse(route, args=[pk]), title=title, current=source == route or source in related)
                 for route, title, pk, related in _destinations(actor, visit, ctx.role, source)
                 if ctx.role in route_roles(route, {})],
    }

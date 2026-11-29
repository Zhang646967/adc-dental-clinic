"""Web service centre cards assembled without changing the native dashboard."""
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db.models import Exists, OuterRef, Subquery

from adc_core.rules import RuleError
from clinical import consents
from clinical.consent_models import ConsentEvent, ConsentVersion
from clinical.encounter_models import ClinicalRecordVersion
from clinical.plan_models import PerformedProcedure, PlanDecision, PlanStepVersion, PlanVersion
from portal.patient_dashboard import dashboard_for
from portal.policies import patient_access
from portal.rescheduling import check_source
from scheduling.models import Visit
from scheduling.resources import current_plan


def _next_visit(access, overview, now):
    visit = overview['next_visit']
    if visit and visit.clinic.is_active:
        return visit
    visits = access.scope(Visit.objects.filter(clinic__is_active=True)).select_related('clinic', 'dentist', 'patient')
    return (visits.filter(status='CHECKED_IN').order_by('scheduled_start', 'pk').first()
            or visits.filter(status='SCHEDULED', scheduled_end__gt=now).order_by('scheduled_start', 'pk').first())


def _visit_card(visit, now):
    if visit is None:
        return None
    plan = current_plan(visit)
    facts = plan.snapshot if plan else {}
    change = False
    if not settings.ADC_READ_ONLY and visit.status == 'SCHEDULED' and visit.scheduled_start > now:
        try:
            check_source(visit)
        except RuleError:
            pass
        else:
            change = True
    return {'id': visit.pk, 'start': visit.scheduled_start, 'end': visit.scheduled_end,
            'clinic': (facts.get('public_clinic') or {'name': visit.clinic.name})['name'],
            'dentist': visit.dentist.name, 'service': (facts.get('service') or {}).get('name'),
            'checked_in': visit.status == 'CHECKED_IN', 'can_change': change}


def _treatment_attention(access):
    if access.delegated:
        return None, None
    latest_plan = PlanVersion.objects.filter(plan_id=OuterRef('version__plan_id')).order_by('-revision')
    steps = PlanStepVersion.objects.filter(version__plan__origin_encounter__visit__patient_id=access.patient_id,
        version__plan__origin_encounter__visit__clinic__is_active=True,
        version_id=Subquery(latest_plan.values('pk')[:1])).filter(~Exists(PerformedProcedure.objects.filter(
            step_version__step_id=OuterRef('step_id'), state='ACTIVE', progress='COMPLETE')))
    pending_plan = steps.filter(~Exists(PlanDecision.objects.filter(step_version_id=OuterRef('pk'))))
    plan_id = pending_plan.order_by('-version_id', 'sequence').values_list('version__plan_id', flat=True).first()

    latest_consent = ConsentVersion.objects.filter(consent_id=OuterRef('consent_id')).order_by('-revision')
    latest_record = ClinicalRecordVersion.objects.filter(encounter_id=OuterRef('source_record__encounter_id')).order_by('-revision')
    choice = PlanDecision.objects.filter(step_version_id=OuterRef('step_version_id')).order_by('-pk')
    published = ConsentEvent.objects.filter(version_id=OuterRef('pk'), action='PUBLISHED')
    decisions = ConsentEvent.objects.filter(version_id=OuterRef('pk'), action__in=consents.DECISIONS)
    pending_consent = ConsentVersion.objects.filter(step_version__in=steps, signer_kind='SELF',
        pk=Subquery(latest_consent.values('pk')[:1]), source_record_id=Subquery(latest_record.values('pk')[:1]),
        patient_snapshot=consents.patient_snapshot(access.patient)).alias(
            patient_choice=Subquery(choice.values('decision')[:1])).filter(
                Exists(published), ~Exists(decisions), patient_choice='ACCEPTED').select_related(
            'step_version__version__plan__origin_encounter__visit', 'source_record')
    for version in pending_consent.order_by('-pk').iterator(chunk_size=20):
        try:
            consents.current_scope(version.step_version, access.patient, version)
        except (RuleError, PermissionDenied):
            continue
        return plan_id, version.step_version_id
    return plan_id, None


def homepage(actor, *, now):
    access = patient_access(actor)
    overview = dashboard_for(actor, access, now=now)
    plan_id, consent_step_id = _treatment_attention(access)
    action = overview['primary_action']
    overview.update(home_visit=_visit_card(_next_visit(access, overview, now), now),
        attention_plan=plan_id, attention_consent=consent_step_id,
        attention_action=action if action['kind'] in ('CONTACT_CLINIC', 'VISIT_FOLLOWUP', 'REPORT_FOLLOWUP') else None)
    return overview

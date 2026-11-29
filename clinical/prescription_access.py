"""Actor and clinic scope for prescribing and independent review."""
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.utils import timezone
from accounts.policies import bindings
from clinical.authority import require_visit_authority
from clinical.prescription_models import PrescriptionDuty
from registry.module_activation import module_enabled
from workspaces.context import require_active

MODULE = 'PRESCRIPTION'
REHEARSAL_REFERENCES = ('C41-SYNTHETIC-REHEARSAL', 'C42-SYNTHETIC-REHEARSAL')


def enabled(clinic_id):
    return module_enabled(clinic_id, MODULE)


def require_enabled(clinic_id):
    if not module_enabled(clinic_id, MODULE):
        raise Http404('当前门诊环境未开通处方办理。')


def active_duties(user_id, kind):
    now = timezone.now()
    rows = PrescriptionDuty.objects.filter(
        user_id=user_id, kind=kind, revoked_at__isnull=True,
        valid_from__lte=now, valid_until__gt=now, clinic__is_active=True,
    )
    return rows if settings.ADC_CLINICAL_SYNTHETIC else rows.exclude(reference__in=REHEARSAL_REFERENCES)


def _duty(actor, clinic_id, kind, *, lock=False):
    require_enabled(clinic_id)
    rows = active_duties(actor.pk, kind).filter(clinic_id=clinic_id)
    if lock:
        rows = rows.select_for_update(of=('self',))
    duty = rows.first()
    if duty is None:
        raise PermissionDenied('当前诊所的处方职责未开通或已失效。')
    return duty


def prescriber(actor, visit, *, lock=False):
    require_enabled(visit.clinic_id)
    scope = require_visit_authority(actor, visit, 'RECORD', always=True, lock=lock)
    return _duty(actor, visit.clinic_id, PrescriptionDuty.Kind.PRESCRIBE, lock=lock), scope


def pharmacist(actor, clinic_id, *, lock=False, kind=PrescriptionDuty.Kind.REVIEW):
    require_active(actor, ('PHARMACIST',), clinic_id)
    grants = bindings(actor).filter(role='PHARMACIST', scope_kind='CLINIC', clinic_id=clinic_id)
    if lock:
        grants = grants.select_for_update(of=('self',))
    if not grants.exists():
        raise PermissionDenied('当前工作身份没有本诊所药师权限。')
    return _duty(actor, clinic_id, kind, lock=lock)

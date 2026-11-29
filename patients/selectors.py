from django.db.models import Q
from accounts.policies import bindings, clinic_ids
from patients.models import Patient
from scheduling.models import Visit


def clinic_patient_scope(clinic_ids):
    return Q(created_in_clinic_id__in=clinic_ids) | Q(pk__in=
        Visit.objects.filter(clinic_id__in=clinic_ids).values('patient_id'))


def active_same_names_in_clinic(clinic_id, *, name, patient_id):
    return Patient.objects.filter(clinic_patient_scope([clinic_id]), name=name,
                                  is_active=True).exclude(pk=patient_id)


def has_active_same_name_in_clinic(patient, clinic_id):
    return active_same_names_in_clinic(clinic_id, name=patient.name, patient_id=patient.pk).exists()


def visible_patients(user):
    if not user.is_authenticated:
        return Patient.objects.none()
    clinics = clinic_ids(user, ("FRONT_DESK",))
    scope = clinic_patient_scope(clinics)
    # Re-read the current binding/account relation, respecting the active role.
    dentist_id = bindings(user).filter(role="DENTIST", scope_kind="SELF_DENTIST",
        user__dentist__isnull=False).values_list("user__dentist_id", flat=True).first()
    if dentist_id is not None:
        from clinical.authority import readable_assigned_visits
        scope |= Q(pk__in=readable_assigned_visits(user,dentist_id).values('patient_id'))
    # Association existence preserves shared-patient access without multiplying
    # each patient by their complete visit history before DISTINCT/pagination.
    return Patient.objects.filter(scope)

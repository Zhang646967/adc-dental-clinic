"""Prepare the explicitly isolated course's example workflow and private role roster."""
import io
import json
import os
from datetime import date, datetime, time, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile
from unittest.mock import patch
from uuid import uuid4

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection, transaction
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from accounts.governance import change_account, create_account, target_token
from accounts.models import UserAccount
from adc_core.rules import BUSINESS_TZ
from care.services import review_allergies
from clinical import encounters, examinations, prescriptions
from clinical.examination_models import ExaminationProject
from clinical.prescription_models import PrescriptionCatalogueItem
from finance.daily_facts import KINDS
from finance.daily_services import confirm_close, prepare_close
from patients.services import create_patient, update_allergies
from portal.models import PatientAccess
from registry import module_activation as activation
from registry.models import Allergy
from scheduling.models import AvailabilitySlot, Visit
from scheduling.resource_models import BookingService
from scheduling.services import change_appointment, create_appointment, create_slot
from supplies import nursing
from workspaces.models import WorkspaceContext


REASON = '隔离课程验收资料'
REVIEW_NAME = 'course_manager_review'
PHARMACY_NAME = 'course_pharmacist'
NURSE_NAME = 'course_nurse'


def workplace(actor, role, clinic=None):
    actor._adc_workspace = WorkspaceContext.objects.create(user=actor, role=role, clinic=clinic, login_channel='STAFF')
    return actor


def _patient(actor, clinic, name):
    return create_patient(actor=actor, clinic_id=clinic.pk, allergy_status='UNKNOWN', details={
        'name': name, 'date_of_birth': date(1996, 7, 1), 'billing_address': '课程合成地址',
        'phone': '000-DEMO', 'email': 'course-patient@example.invalid',
        'emergency_name': '课程联系人', 'emergency_phone': '000-DEMO',
    })


def _appointments(front, clinic, service, assignments, now):
    day = now.astimezone(BUSINESS_TZ).date()
    opening = datetime.combine(day, time(9), BUSINESS_TZ)
    # Build today's fictional bookings in normal chronological order even if
    # an isolated course installation is initialized after the last clinic slot.
    with patch('django.utils.timezone.now', return_value=opening - timedelta(hours=1)):
        visits = []
        for patient, doctor, offset in assignments:
            start = opening + timedelta(minutes=offset)
            slots = AvailabilitySlot.objects.filter(clinic=clinic, dentist_id=doctor.dentist_id, is_active=True)
            slot = slots.filter(starts_at__lte=start, ends_at__gte=start + timedelta(minutes=service.duration_minutes)).first()
            if not slot:
                slot = create_slot(actor=front, clinic_id=clinic.pk, dentist_id=doctor.dentist_id,
                                   start=opening, end=opening + timedelta(hours=4))
            visits.append(create_appointment(actor=front, patient_no=patient.patient_no, slot_id=slot.pk,
                service_id=service.pk, start=start, end=start + timedelta(minutes=service.duration_minutes)))
    # Concurrent visits from two dentists reserve separate chairs. Keep the
    # third patient on the schedule so the front desk can verify their allergy.
    for index, visit in enumerate(visits[:2]):
        visits[index] = change_appointment(actor=front, visit_id=visit.pk,
            expected_version=visit.lock_version, action='check_in')
    return visits


def _record(doctor, visit):
    head, _ = encounters.start_encounter(actor=doctor, visit_id=visit.pk,
        expected_visit_version=visit.lock_version, operation_id=uuid4())
    encounters.change_draft(actor=doctor, visit_id=visit.pk, expected_revision=head.revision,
        operation_id=uuid4(), action='NOTES', fields={
            'chief_complaint': '核对本次口腔检查', 'examination': '检查记录 #36[O]',
            'history_review': 'UNAVAILABLE', 'history_id': None, 'history_discrepancy': '',
            'history_assessment': '合成就诊记录，未引用患者自述。', 'dentition': 'PERMANENT',
            'observed_at': timezone.now().isoformat(),
        })
    draft = encounters.prepare_record(actor=doctor, visit_id=visit.pk)
    encounters.confirm_record(actor=doctor, proposal_token=draft['proposal_token'], confirmed=True)
    visit.refresh_from_db()
    review_allergies(actor=doctor, visit_id=visit.pk, expected_version=visit.lock_version,
        patient_version=visit.patient.allergy_info_version, status='NO_KNOWN', allergy_ids=())
    visit.refresh_from_db()
    return prescriptions.current_record(visit)


def _report(doctor, reviewer, visit, project):
    _, token = examinations.prepare_order(doctor, visit, project.pk, '核对本次课程检查结果')
    order, _ = examinations.confirm(actor=doctor, proposal_token=token, confirmed=True)
    for action, actor, fields in (
        ('EXECUTE', doctor, {'performed_at': visit.attended_at.isoformat(), 'source_reference': 'COURSE-W7-EXAM'}),
        ('SUBMIT', doctor, {'body': '课程合成检查结果。患者可查看发布版本。'}),
        ('APPROVE', reviewer, {}),
        ('PUBLISH', doctor, {'followup_kind': 'NONE'}),
    ):
        order.refresh_from_db()
        _, token = examinations.prepare_action(actor, order, action, fields)
        examinations.confirm(actor=actor, proposal_token=token, confirmed=True)


@sensitive_variables()
def prepare_course_experience(*, technical, manager, front, clinic, credentials, filename):
    if (not os.environ.get('ADC_G4_MAINTENANCE') == '1' or os.environ.get('ADC_CLINIC_INSTALLATION')
            or not settings.ADC_CLINICAL_SYNTHETIC or settings.ADC_READ_ONLY
            or connection.settings_dict['NAME'] != 'adc_rc_demo'):
        raise CommandError('The isolated writable course database is required.')
    roster_file = Path(filename)
    if not roster_file.is_absolute() or roster_file.exists() or not roster_file.parent.is_dir():
        raise CommandError('Provide a new roster file in the configured private course directory.')

    now = timezone.now()
    password = credentials[technical.username]
    manager, front = workplace(manager, 'MANAGER', clinic), workplace(front, 'FRONT_DESK', clinic)
    doctor = workplace(UserAccount.objects.get(username=f'p1_c{clinic.pk:03}_doctor1'), 'DENTIST')
    reviewer = workplace(UserAccount.objects.get(username=f'p1_c{clinic.pk:03}_doctor2'), 'DENTIST')
    service = BookingService.objects.get(department__clinic=clinic, code='P1_CHECK')
    owner = PatientAccess.objects.select_related('patient').get(user__username='patient_demo_a')
    roster_users = {'front': front.username, 'dentist': doctor.username, 'nurse': NURSE_NAME,
                    'pharmacist': PHARMACY_NAME, 'finance': 'finance_demo', 'manager': manager.username,
                    'hq': 'hq_demo', 'technical': technical.username, 'owner': owner.user.username,
                    'manager_review': REVIEW_NAME, 'finance_review': 'p1_finance_review'}
    clinic_roles = {'front', 'nurse', 'pharmacist', 'manager', 'manager_review'}

    with transaction.atomic():
        created = {}
        for username in (REVIEW_NAME, PHARMACY_NAME, NURSE_NAME):
            created[username] = create_account(actor=technical, username=username, password=credentials[username],
                operator_password=password, reason=REASON)
        second = created[REVIEW_NAME]
        change_account(actor=technical, target_id=second.pk, token=target_token(technical, second),
            action='grant', role='MANAGER', clinic_id=clinic.pk, operator_password=password, reason=REASON)

        setup = {'stdout': io.StringIO()}
        rx_args = ['--synthetic-only', '--operator', technical.username, '--clinic', clinic.clinic_code]
        for prescriber in (doctor, reviewer):
            call_command('configure_prescription_rehearsal', *rx_args, 'provision', '--prescriber', prescriber.username,
                         '--pharmacist', PHARMACY_NAME, **setup)
        call_command('configure_prescription_rehearsal', *rx_args, 'dispensing', '--pharmacist', PHARMACY_NAME,
                     '--price', 'C41-SIM-A=12.00', **setup)
        call_command('configure_supplies_rehearsal', *rx_args, 'nurse', '--user', NURSE_NAME,
                     '--duty', 'EXECUTE', **setup)
        call_command('configure_examination_rehearsal', '--synthetic-only', '--operator', technical.username,
                     '--service', str(service.pk), '--code', 'COURSE-TEXT', 'provision',
                     '--name', '口腔检查结果', '--examiner', doctor.username, '--reviewer', reviewer.username, **setup)

    # Nursing's database guard evaluates the duty at transaction start.
    # Start a new transaction after the scoped duties take effect.
    with transaction.atomic():
        pharmacy = workplace(created[PHARMACY_NAME], 'PHARMACIST', clinic)
        nurse = workplace(created[NURSE_NAME], 'NURSE', clinic)
        twin = _patient(front, clinic, owner.patient.name)
        waiting = _patient(front, clinic, '课程候诊患者')
        allergen = Allergy.objects.get(code='LATEX')
        update_allergies(actor=front, patient_id=waiting.pk, clinic_id=clinic.pk,
            expected_version=waiting.allergy_info_version, status='KNOWN', allergy_ids=[allergen.pk])
        visits = _appointments(front, clinic, service, [
            (owner.patient, doctor, 0), (twin, reviewer, 0), (waiting, doctor, service.duration_minutes),
        ], now)
        item = PrescriptionCatalogueItem.objects.get(clinic=clinic, code='C41-SIM-A')
        for index, (prescriber, visit) in enumerate(zip((doctor, reviewer), visits[:2])):
            record = _record(prescriber, visit)
            _, token = prescriptions.prepare_submit(prescriber, visit, record.pk, None, REASON,
                [dict(item_id=item.pk, dose='1', frequency=1, days=2, quantity=2)])
            version, _ = prescriptions.confirm(prescriber, token, True)
            if index == 1:
                _, token = prescriptions.prepare_decision(pharmacy, version, 'APPROVED', REASON)
                prescriptions.confirm(pharmacy, token, True)
                # The approved, unissued version is visible to the dispenser.
            else:
                project = ExaminationProject.objects.get(service=service, code='COURSE-TEXT')
                _report(doctor, reviewer, visit, project)
                _, token = nursing.prepare(nurse, visit, nursing.Kind.ESCALATE,
                    {'observed_at': timezone.now().isoformat(), 'reason': '合成护理交接，请医师复核观察结果。'})
                nursing.confirm(nurse, token, True)

        data = activation.prepare_activation_request(actor=manager, module_code='PRESCRIPTION',
            operating_mode='REHEARSAL', reason=REASON)
        activation.confirm_activation_request(actor=manager, proposal_token=data['proposal_token'],
                                              operator_password=credentials[manager.username], confirmed=True)
        roles = {key: dict(username=username, password=credentials[username],
                           **({'clinic_id': clinic.pk} if key in clinic_roles else {}))
                 for key, username in roster_users.items()}
        roster = dict(purpose='course-role-experience-v1', database='adc_rc_demo',
                      expires_at=(now+timedelta(days=21)).isoformat(), roles=roles)
        if Visit.objects.filter(pk__in=[visit.pk for visit in visits], clinic=clinic).count() != 3:
            raise CommandError('The isolated course visits could not be verified.')

    data = prepare_close(actor=manager, business_date=now.astimezone(BUSINESS_TZ).date().isoformat(),
        declared={key: '0.00' for key in KINDS}, evidence='课程核对：当日未发生收付款', reason=REASON)
    confirm_close(actor=manager, proposal_token=data['proposal_token'], confirmed=True)

    # Readers never observe a partially written roster. Only the course's
    # bootstrap and web services receive the dedicated volume.
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=roster_file.parent, delete=False) as output:
        try:
            os.fchmod(output.fileno(), 0o600)
            json.dump(roster, output, ensure_ascii=False)
            output.flush()
            os.fsync(output.fileno())
            os.replace(output.name, roster_file)
        except BaseException:
            Path(output.name).unlink(missing_ok=True)
            raise
    return {'role_count': 9, 'review_accounts': 2, 'visit_count': 3, 'published_report_count': 1}

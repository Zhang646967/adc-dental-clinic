"""Clinic-scoped schedule board and no-script list regression on PostgreSQL."""
from datetime import timedelta
from unittest.mock import patch

from django.test import TransactionTestCase
from django.urls import reverse

from accounts.models import RoleAssignment, UserAccount
from care.models import AuditEvent
from care.services import complete_visit
from clinical.encounter_models import ClinicalEncounter
from patients.models import Patient
from registry.models import Dentist
from scheduling.models import AvailabilitySlot, Visit
from scheduling.resource_models import ResourceBinding, ResourceBlock, ResourceClaim, TreatmentRoom
from scheduling.resources import ResourceCalendar
from tests.test_reception_resources import ResourceFixture
from tests.workspace_client import WorkspaceClient
from workspaces.models import WorkspaceContext


class ScheduleBoardTests(ResourceFixture, TransactionTestCase):
    def setUp(self):
        self.resources()
        self.browser = WorkspaceClient()
        self.browser.force_login(self.front)
        self.url = reverse('schedule_calendar')

    def calendar(self, *, display='board', clock=None, **query):
        now = clock or (self.t + timedelta(minutes=60))
        with patch('scheduling.calendar.timezone.now', return_value=now):
            return self.browser.get(self.url, {'day': self.t.date(), 'mode': 'day', 'display': display, **query})

    def other_clinic_visit(self, patient):
        dentist = Dentist.objects.create(employee_no='W6B-FOREIGN', name='隔离乙店医师',
            date_of_birth=self.d1.date_of_birth, home_address='隔离', phone='000', email='outside@example.invalid')
        slot = AvailabilitySlot.objects.create(clinic=self.b, dentist=dentist, starts_at=self.t,
            ends_at=self.t + timedelta(hours=4))
        return Visit.objects.create(clinic=self.b, dentist=dentist, availability_slot=slot, patient=patient,
            scheduled_start=self.t, scheduled_end=self.t + timedelta(minutes=30))

    def test_clinic_scope_same_name_and_read_only_fallback(self):
        appointment = self.booking()
        appointment.chief_complaint = '隔离病史禁止进入排班看板'
        appointment.save(update_fields=['chief_complaint'])
        local_name = self.p1.name
        outside = Patient.objects.create(created_in_clinic=self.b, name=local_name,
            date_of_birth=self.p1.date_of_birth, phone='000', emergency_name='隔离联系人')
        foreign = self.other_clinic_visit(outside)
        before = tuple(model.objects.count() for model in (Visit, ResourceClaim, AuditEvent))

        response = self.calendar()
        self.assertContains(response, 'class="calendar-board-scroll"')
        self.assertContains(response, local_name)
        self.assertContains(response, self.service.name)
        self.assertContains(response, self.room.name)
        self.assertContains(response, 'data-calendar-metric="appointments">1')
        self.assertNotContains(response, 'status-danger">同名')
        self.assertNotContains(response, '隔离乙店医师')
        self.assertNotContains(response, foreign.visit_no)
        self.assertNotContains(response, reverse('visit_detail', args=[foreign.pk]))
        self.assertNotContains(response, appointment.chief_complaint)
        self.assertEqual(before, tuple(model.objects.count() for model in (Visit, ResourceClaim, AuditEvent)))

        duplicate = Patient.objects.create(created_in_clinic=self.a, name=local_name,
            date_of_birth=self.p1.date_of_birth, phone='000', emergency_name='不展示第二位患者')
        response = self.calendar()
        self.assertContains(response, 'status-danger">同名')
        self.assertNotContains(response, duplicate.patient_no)
        self.assertNotContains(response, duplicate.emergency_name)
        duplicate.is_active = False
        duplicate.save(update_fields=['is_active'])
        self.assertNotContains(self.calendar(), 'status-danger">同名')

        response = self.calendar(display='list')
        self.assertContains(response, appointment.visit_no)
        self.assertNotContains(response, 'class="calendar-board-scroll"')
        self.assertNotContains(response, local_name)
        self.assertContains(response, '时间轴看板')

    def test_daily_counts_cover_clinic_not_dentist_filter_and_signed_in_progress(self):
        physician = UserAccount.objects.create_user(username='calendar_dentist', dentist=self.d2)
        RoleAssignment.objects.create(user=physician, role='DENTIST', scope_kind='SELF_DENTIST')
        physician._adc_workspace = WorkspaceContext.objects.create(user=physician, role='DENTIST')
        waiting = self.booking()
        in_care = self.booking(patient=self.p2, slot=self.slot2)
        checked_in_time = self.t + timedelta(minutes=30)
        Visit.objects.filter(pk__in=[waiting.pk, in_care.pk]).update(
            status='CHECKED_IN', attended=True, attended_at=checked_in_time,
        )
        ClinicalEncounter.objects.create(visit=in_care, opened_by=physician)
        completed = self.booking(patient=self.p2, slot=self.slot2, start=self.t + timedelta(hours=2))
        Visit.objects.filter(pk=completed.pk).update(status='CHECKED_IN', attended=True,
            attended_at=self.t + timedelta(hours=2))
        with patch('care.services.timezone.now', return_value=self.t + timedelta(hours=2, minutes=15)):
            complete_visit(actor=physician, visit_id=completed.pk, expected_version=completed.lock_version,
                outcome='NO_TREATMENT', reason='隔离库无治疗核验')

        response = self.calendar(clock=self.t + timedelta(hours=3))
        self.assertContains(response, 'data-calendar-metric="appointments">3')
        self.assertContains(response, 'data-calendar-metric="waiting">1')
        self.assertContains(response, 'data-calendar-metric="in-care">1')
        self.assertContains(response, 'data-calendar-metric="completed">1')
        self.assertContains(response, '已候诊 150 分钟')
        self.assertContains(response, 'data-calendar-status="IN_CARE"')
        self.assertContains(response, 'data-calendar-status="CLOSED_NO_TREATMENT"')

        response = self.calendar(clock=self.t + timedelta(hours=3), dentist=self.d1.pk)
        self.assertContains(response, 'data-calendar-metric="appointments">3')
        self.assertNotContains(response, 'data-calendar-status="IN_CARE"')
        self.assertContains(response, 'data-calendar-status="CHECKED_IN"')

    def test_free_windows_exclude_paused_and_unavailable_rooms(self):
        self.assertContains(self.calendar(), 'data-calendar-metric="free">2')
        self.slot2.booking_paused = True
        self.slot2.save(update_fields=['booking_paused'])
        self.assertContains(self.calendar(), 'data-calendar-metric="free">1')
        ResourceBlock.objects.create(clinic=self.a, room=self.room, starts_at=self.t,
            ends_at=self.t + timedelta(hours=8), reason='隔离环境椅位停用', recorded_by=self.manager)
        self.assertContains(self.calendar(), 'data-calendar-metric="free">0')

    def test_one_physician_has_separate_columns_for_recorded_rooms(self):
        self.booking()
        new_room = TreatmentRoom.objects.create(department=self.department, code='ROOM2', name='隔离第二诊室')
        ResourceBinding.objects.create(asset=self.asset('W6B-EXTRA-CHAIR', 'CHAIR'), room=new_room)
        start = self.t + timedelta(hours=2)
        end = start + timedelta(minutes=self.service.duration_minutes)
        resources = ResourceCalendar(self.a.pk, start, end)
        options = resources.bundles(self.service, self.d1.pk, start, end)
        selected = next(bundle for bundle in options if bundle['room']['id'] == new_room.pk)
        self.booking(patient=self.p2, start=start, resource_snapshot=selected)
        response = self.calendar()
        self.assertEqual(response.status_code, 200)
        rooms = {lane['room'] for lane in response.context['board']['lanes'] if lane['dentist'] == self.d1.name}
        self.assertEqual(rooms, {self.room.name, new_room.name})

    def test_only_today_has_beijing_current_time_marker(self):
        self.assertNotContains(self.calendar(clock=self.t - timedelta(days=1)), 'data-calendar-now')
        response = self.calendar(clock=self.t + timedelta(minutes=73))
        self.assertContains(response, 'data-current-minute="613"')
        self.assertContains(response, 'data-calendar-now')
        self.assertContains(response, '08:00')
        self.assertContains(response, '20:00')

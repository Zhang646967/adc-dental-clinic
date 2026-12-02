"""Role-specific guidance and scoped front desk calendar projections."""
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from care.models import AuditEvent
from patients.models import Patient
from portal.course_roles import EXPERIENCE_COPY, ROLE_OPTIONS, _experience_cards
from scheduling.models import Visit
from tests.fixtures import FixtureMixin


class ProfessionalExperienceCopyTests(SimpleTestCase):
    def test_public_cards_distinguish_authorized_roles_from_lookalike_accounts(self):
        keys = ('owner', 'delegate', 'medical', 'manager', 'manager_review', 'finance', 'finance_review')
        roster = {key: {'username': 'trial_' + key, 'password': 'fixture-password'} for key in keys}
        request = SimpleNamespace(user=SimpleNamespace(is_authenticated=False))
        clinic = SimpleNamespace(name='隔离门诊')

        def eligible(key, entry):
            return SimpleNamespace(pk=keys.index(key)) if entry else None

        with (patch('portal.course_roles.experience_roster', return_value=roster),
              patch('portal.course_roles.eligible_account', side_effect=eligible),
              patch('portal.course_roles._password_matches', return_value=True),
              patch('portal.course_roles._experience_clinic', return_value=clinic)):
            cards = {row['key']: row for row in _experience_cards(request)}

        self.assertEqual(set(EXPERIENCE_COPY), set(ROLE_OPTIONS))
        self.assertEqual(set(cards), set(keys))
        self.assertIn('未读报告', cards['owner']['highlight'])
        expected = {
            'delegate': ('预约代办', '预约、改期与候补', '临床和费用信息的隔离'),
            'medical': ('医疗代理', '治疗方案和医疗告知', '费用清单隔离'),
            'manager_review': ('复核店长', '门店能力启停与运营审批', '四眼复核'),
            'finance_review': ('复核财务', '预收抵扣与日结交接', '发起人与复核人职责分离'),
        }
        for key, (label, purpose, highlight) in expected.items():
            with self.subTest(key=key):
                row = cards[key]
                self.assertEqual(row['label'], label)
                self.assertIn(purpose, row['purpose'])
                self.assertIn(highlight, row['highlight'])
                self.assertNotIn('未读报告', row['highlight'])
                self.assertNotIn('本人获准查阅的报告', row['purpose'])
                self.assertEqual(row['review'], key.endswith('_review'))
                rendered = render_to_string('portal/_experience_matrix.html',
                                            {'experience_roles': [row], 'csrf_token': 'fixture-csrf'})
                self.assertIn('30 秒验收看点', rendered)
                self.assertIn(purpose, rendered)
                self.assertIn(highlight, rendered)
                self.assertNotIn('fixture-password', rendered)
        for key in ('manager', 'finance'):
            self.assertNotEqual(cards[key]['highlight'], cards[key + '_review']['highlight'])


class ProfessionalCalendarTests(FixtureMixin, TestCase):
    def setUp(self):
        self.make_fixture()
        self.t = timezone.localtime(self.t).replace(hour=9, minute=0, second=0, microsecond=0)
        self.slot1.starts_at = self.t
        self.slot1.ends_at = self.t + timedelta(hours=4)
        self.slot1.save(update_fields=['starts_at', 'ends_at'])
        self.client.force_login(self.front)

    def visit(self, patient, offset, status='SCHEDULED', **fields):
        start = self.t + timedelta(minutes=offset)
        return Visit.objects.create(patient=patient, clinic=self.a, dentist=self.d1, availability_slot=self.slot1,
                                    scheduled_start=start, scheduled_end=start + timedelta(minutes=30),
                                    status=status, **fields)

    def test_only_current_clinic_same_name_cards_show_distinct_number_tails(self):
        other = Patient.objects.create(created_in_clinic=self.a, name=self.p1.name,
                                       date_of_birth=self.p1.date_of_birth, phone='000', emergency_name='隔离联系人')
        self.visit(self.p1, 0)
        self.visit(other, 30, status='CANCELLED', cancellation_party='PATIENT', cancellation_reason='合成取消')
        replaced = self.visit(self.p1, 60, status='RESCHEDULED')
        self.visit(self.p1, 120, replaces_visit=replaced)
        # A different name appears on the local schedule without an identifier on its card.
        self.visit(self.p2, 90)
        before = list(Visit.objects.order_by('id').values())
        audit_count = AuditEvent.objects.count()

        response = self.client.get(reverse('schedule_calendar'), {
            'day': timezone.localtime(self.t).date(), 'mode': 'day', 'display': 'board',
        })
        for patient in (self.p1, other):
            self.assertContains(response, f'尾段 {patient.patient_no[-8:]}')
            self.assertNotContains(response, patient.patient_no)
        self.assertContains(response, self.p2.name)
        self.assertNotContains(response, f'尾段 {self.p2.patient_no[-8:]}')
        self.assertContains(response, 'data-calendar-release-control hidden')
        self.assertContains(response, 'calendar-card-released', count=2)
        self.assertContains(response, 'data-calendar-status="CANCELLED"')
        self.assertContains(response, 'data-calendar-status="RESCHEDULED"')
        self.assertEqual(list(Visit.objects.order_by('id').values()), before)
        self.assertEqual(AuditEvent.objects.count(), audit_count)

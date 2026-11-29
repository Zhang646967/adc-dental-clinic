"""Workbench shell behavior through real routes, workspace grants and PostgreSQL."""
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import AnonymousUser
from django.db import DatabaseError, connection
from django.test import Client, TransactionTestCase, override_settings
from django.test.html import Element, parse_html
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from accounts.models import RoleAssignment, UserAccount
from adc_core.context import sidebar_badges
from adc_core.rules import BUSINESS_TZ
from clinical.prescription_models import PrescriptionDuty
from coordination.models import CoordinationTask
from registry.module_activation_models import ClinicModuleActivationRequest
from scheduling.models import AvailabilitySlot, Visit
from supplies.models import NursingDuty
from tests.test_dispensing import DispensingFixture
from tests.test_v04 import V04Fixture
from tests.workspace_client import WorkspaceClient
from workspaces.context import SESSION_KEY
from workspaces.models import WorkspaceContext
from workspaces.rules import ROLES


def node_at(node, tag, **attributes):
    if not isinstance(node, Element):
        return None
    if node.name == tag and attributes.items() <= dict(node.attributes).items():
        return node
    for child in node.children:
        found = node_at(child, tag, **attributes)
        if found is not None:
            return found
    return None


@override_settings(ADC_PRESCRIPTION_REHEARSAL=True, ADC_DISPENSING_REHEARSAL=True, ADC_STOCK_REHEARSAL=True)
class GuiWorkbenchTests(V04Fixture, TransactionTestCase):
    def setUp(self):
        self.set_up_v04()
        self.now = timezone.now().astimezone(BUSINESS_TZ).replace(hour=9, minute=0, second=0, microsecond=0)

    def employee(self, role, scope, *, duty_model=None, kinds=()):
        actor = UserAccount.objects.create_user(username='workbench_' + role.lower())
        clinics = (self.a, self.b) if scope == 'CLINIC' else (None,)
        for clinic in clinics:
            RoleAssignment.objects.create(user=actor, role=role, scope_kind=scope, clinic=clinic)
            for kind in kinds:
                duty_model.objects.create(
                    user=actor, clinic=clinic, kind=kind, reference='SYNTHETIC-WORKBENCH',
                    valid_from=self.now - timedelta(days=1), valid_until=self.now + timedelta(days=1),
                )
        return actor

    def login(self, actor):
        client = WorkspaceClient()
        client.force_login(actor)
        return client

    def nav(self, response):
        self.assertEqual(response.status_code, 200)
        return node_at(parse_html(response.content.decode()), 'nav', id='workspace-navigation')

    def visit(self, *, clinic, start, checked_in=False):
        dentist, patient = (self.d1, self.p1) if clinic == self.a else (self.d2, self.p2)
        end = start + timedelta(minutes=30)
        slot = AvailabilitySlot.objects.create(clinic=clinic, dentist=dentist, starts_at=start, ends_at=end)
        return Visit.objects.create(clinic=clinic, dentist=dentist, patient=patient, availability_slot=slot,
            scheduled_start=start, scheduled_end=end, status='CHECKED_IN' if checked_in else 'SCHEDULED',
            attended=checked_in, attended_at=start if checked_in else None)

    def test_all_nine_roles_land_on_their_existing_route_and_privileged_shortcuts(self):
        roles = {'FRONT_DESK': self.front, 'MANAGER': self.manager, 'SYSADMIN': self.tech,
                 'DENTIST': self.doctor, 'PATIENT': self.pa,
                 'FINANCE': self.employee('FINANCE', 'CHAIN'), 'HQ': self.employee('HQ', 'CHAIN'),
                 'PHARMACIST': self.employee('PHARMACIST', 'CLINIC', duty_model=PrescriptionDuty,
                                             kinds=('REVIEW', 'DISPENSE')),
                 'NURSE': self.employee('NURSE', 'CLINIC', duty_model=NursingDuty,
                                        kinds=('EXECUTE', 'STERILITY'))}
        for role, actor in roles.items():
            with self.subTest(role=role):
                response = self.login(actor).get(reverse(ROLES[role][1]), follow=True)
                self.assertEqual(response.status_code, 200)
                if role == 'PATIENT':
                    self.assertNotContains(response, 'staff-shell-enabled')
                    continue
                self.assertIsNotNone(self.nav(response))
                self.assertContains(response, 'class="skip"')
                self.assertContains(response, 'name="csrfmiddlewaretoken"')
                self.assertContains(response, 'name="workspace_token"')
                root = parse_html(response.content.decode())
                shortcuts = node_at(root, 'nav', **{'class': 'desk-shortcuts'})
                expected = {'FRONT_DESK', 'DENTIST', 'MANAGER', 'HQ'}
                self.assertEqual(shortcuts is not None, role in expected)
                if shortcuts:
                    self.assertEqual(reverse('patients') in str(shortcuts), role in ('FRONT_DESK', 'DENTIST'))
                    self.assertIn(reverse('visits'), str(shortcuts))
                self.assertNotIn(actor.username, str(node_at(root, 'header', **{'class': 'topbar'})))

    def test_badges_and_navigation_follow_clinic_selection_and_do_not_project_names(self):
        future = self.now + timedelta(hours=1)
        self.visit(clinic=self.a, start=future, checked_in=True)
        self.visit(clinic=self.b, start=future, checked_in=True)
        self.visit(clinic=self.b, start=future + timedelta(hours=1), checked_in=True)
        for slot in (self.slot1, self.slot2):
            CoordinationTask.objects.create(slot=slot, created_by=self.front, purpose='REPLACE',
                                            opening_reason='PLAN_CHANGE', creation_operation=uuid4())
        client = self.login(self.front)
        with patch('django.utils.timezone.now', return_value=self.now):
            first = client.get(reverse('visits'))
            self.assertEqual(first.status_code, 200)
            markup = str(self.nav(first))
            self.assertRegex(markup, r'今日候诊\s*</span>\s*1')
            self.assertNotIn(self.p1.name, markup)
            self.assertNotIn(self.p2.name, markup)
            self.assertNotIn(self.b.name, markup)
            self.assertEqual(client.post(reverse('activate_clinic'), {'clinic': self.b.pk}).status_code, 302)
            second = client.get(reverse('visits'))
            self.assertEqual(second.status_code, 200)
            self.assertRegex(str(self.nav(second)), r'今日候诊\s*</span>\s*2')
        ctx = WorkspaceContext.objects.get(pk=client.session[SESSION_KEY])
        self.assertEqual(sidebar_badges(self.front, ctx)['coordination_task_list'], 1)

    def test_manager_review_badge_excludes_own_and_other_clinic_requests(self):
        for clinic, role_actor, module in ((self.a, self.manager, 'DISPENSING'),
                                           (self.a, self.front, 'PRESCRIPTION'),
                                           (self.b, self.front, 'PRESCRIPTION')):
            ClinicModuleActivationRequest.objects.create(
                clinic=clinic, requested_by=role_actor, module_code=module, operating_mode='REHEARSAL',
                based_on_revision=0, reason='合成权限核对', operation_id=uuid4(),
            )
        client = self.login(self.manager)
        ctx = WorkspaceContext.objects.get(pk=client.session[SESSION_KEY])
        self.assertEqual(sidebar_badges(self.manager, ctx), {'clinic_module_admin': 1})
        self.assertIn(reverse('clinic_module_admin'), str(self.nav(client.get(reverse('manager_home')))))

    def test_nursing_badge_requires_local_execution_duty_and_shows_no_cross_store_count(self):
        actor = self.employee('NURSE', 'CLINIC', duty_model=NursingDuty, kinds=('EXECUTE', 'STERILITY'))
        self.visit(clinic=self.a, start=self.now, checked_in=True)
        self.visit(clinic=self.b, start=self.now, checked_in=True)
        self.visit(clinic=self.b, start=self.now + timedelta(hours=1), checked_in=True)
        client = self.login(actor)
        ctx = WorkspaceContext.objects.get(pk=client.session[SESSION_KEY])
        self.assertEqual(sidebar_badges(actor, ctx), {'nursing_queue': 1})
        NursingDuty.objects.filter(user=actor, clinic=self.a, kind='EXECUTE').update(revoked_at=self.now)
        self.assertEqual(sidebar_badges(actor, ctx), {})
        response = client.get(reverse('nursing_queue'), follow=True)
        markup = str(self.nav(response))
        self.assertNotIn(f'href="{reverse("nursing_queue")}"', markup)
        self.assertIn(f'href="{reverse("sterile_packs")}"', markup)

    @override_settings(ADC_REQUIRE_HIGH_PRIVILEGE_MFA=True)
    def test_anonymous_public_and_pending_mfa_do_not_query_badges(self):
        manager = Client()
        manager.force_login(self.manager)
        front = self.login(self.front)
        with patch('adc_core.context.sidebar_badges', side_effect=AssertionError('must not query')):
            self.assertNotContains(Client().get(reverse('public_home')), 'staff-shell-enabled')
            self.assertNotContains(front.get(reverse('public_home')), 'staff-shell-enabled')
            response = manager.get(reverse('manager_home'), follow=True)
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, 'staff-shell-enabled')
        with self.assertNumQueries(0):
            self.assertEqual(sidebar_badges(AnonymousUser(), None), {})

    @override_settings(ADC_READ_ONLY=True)
    def test_error_only_omits_badges_and_read_only_logout_remains_a_post(self):
        client = self.login(self.front)
        ctx = WorkspaceContext.objects.get(pk=client.session[SESSION_KEY])
        with patch('adc_core.context._clinic_badges', side_effect=DatabaseError('synthetic failure')):
            response = client.get(reverse('visits'))
        self.assertContains(response, '当前为只读模式')
        self.assertNotContains(response, 'synthetic failure')
        self.assertNotContains(response, 'desk-nav-count')
        self.assertContains(response, f'<form method="post" action="{reverse("logout")}">', html=False)
        self.assertEqual(sidebar_badges(self.front, ctx)['visits'], 0)
        WorkspaceContext.objects.filter(pk=ctx.pk).update(revision=ctx.revision + 1)
        with CaptureQueriesContext(connection) as queries:
            self.assertEqual(sidebar_badges(self.front, ctx), {})
        self.assertFalse(any('adc_visit' in query['sql'] for query in queries))


@override_settings(ADC_PRESCRIPTION_REHEARSAL=True, ADC_DISPENSING_REHEARSAL=True)
class PharmacyWorkbenchTests(DispensingFixture, TransactionTestCase):
    def test_pending_prescribing_and_remaining_dispensing_counts_follow_the_saved_state(self):
        self.setup_dispensing()
        client = WorkspaceClient()
        client.force_login(self.rx_user)
        scope = WorkspaceContext.objects.get(pk=client.session[SESSION_KEY])
        self.assertEqual(sidebar_badges(self.rx_user, scope), {'prescription_review_queue': 1, 'dispensing_queue': 0})
        line = self.priced()
        self.assertEqual(sidebar_badges(self.rx_user, scope), {'prescription_review_queue': 0, 'dispensing_queue': 1})
        self.perform('ISSUE', line_id=line.pk, quantity=line.ordered_quantity)
        self.assertEqual(sidebar_badges(self.rx_user, scope), {'prescription_review_queue': 0, 'dispensing_queue': 0})

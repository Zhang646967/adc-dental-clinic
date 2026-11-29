import json
from datetime import timedelta

from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import RoleAssignment, UserAccount
from clinical.prescription_models import PrescriptionDuty
from supplies.models import NursingDuty
from tests.fixtures import FixtureMixin
from tests.workspace_client import WorkspaceClient
from workspaces.context import SESSION_KEY
from workspaces.models import WorkspaceContext


@override_settings(ADC_PRESCRIPTION_REHEARSAL=True, ADC_STOCK_REHEARSAL=True, AI_MODE='demo')
class ClinicAssistantRoleTests(FixtureMixin, TransactionTestCase):
    def setUp(self):
        self.make_fixture()
        self.foreign_visit = self.book(patient_no=self.p2.patient_no, slot_id=self.slot2.pk)

    def employee(self, role, model, kind):
        user = UserAccount.objects.create_user(username='scoped_' + role.lower())
        RoleAssignment.objects.create(user=user, role=role, scope_kind='CLINIC', clinic=self.a)
        now = timezone.now()
        model.objects.create(user=user, clinic=self.a, kind=kind, reference='SYNTHETIC-ASSISTANT',
                             valid_from=now - timedelta(days=1), valid_until=now + timedelta(days=1))
        return user

    def chat(self, client, message, audience='staff'):
        return client.post(reverse('assistant_api', args=[audience]), data=json.dumps({'message': message}),
                           content_type='application/json', HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)

    def test_current_clinic_roles_have_only_authorized_assistant_links_and_no_visit_facts(self):
        for role, model, kind in (('PHARMACIST', PrescriptionDuty, 'REVIEW'), ('NURSE', NursingDuty, 'EXECUTE')):
            with self.subTest(role=role):
                user = self.employee(role, model, kind)
                client = WorkspaceClient(enforce_csrf_checks=True)
                client.force_login(user)
                ctx = WorkspaceContext.objects.get(pk=client.session[SESSION_KEY])
                self.assertEqual((ctx.role, ctx.clinic_id), (role, self.a.pk))
                self.assertEqual(client.get(reverse('staff_assistant')).status_code, 200)
                self.assertEqual(client.get(reverse('visits')).status_code, 403)
                for intent, message in (('overview', '今日概览'), ('help', '我能做什么'),
                                        ('clinical', '用药剂量'), ('accessibility', '字体放大')):
                    with self.subTest(intent=intent):
                        response = self.chat(client, message)
                        self.assertEqual(response.status_code, 200)
                        result = response.json()
                        self.assertEqual(result['intent'], intent)
                        self.assertEqual(result['facts'], [])
                        if intent in ('overview', 'help'):
                            self.assertTrue(result['links'])
                        if intent == 'accessibility':
                            self.assertIn('网页可用键盘导航', result['answer'])
                            self.assertIn('无需使用聊天', result['answer'])
                        for private in (self.b.name, self.p2.name, self.p2.patient_no, self.foreign_visit.visit_no):
                            self.assertNotContains(response, private)
                        for link in result['links']:
                            self.assertEqual(client.get(link['url'], follow=True).status_code, 200)
                self.assertEqual(self.chat(client, '预约', 'patient').status_code, 403)
                WorkspaceContext.objects.filter(pk=ctx.pk).update(clinic_id=None)
                self.assertEqual(self.chat(client, '今日概览').status_code, 409)
                inactive = Client()
                inactive.force_login(user)
                self.assertEqual(inactive.get(reverse('staff_assistant')).status_code, 302)

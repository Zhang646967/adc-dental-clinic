"""Check dashboard hierarchy and authorized account and plan navigation."""
import json
import re
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import RoleAssignment, UserAccount
from care.models import AuditEvent
from portal.models import PatientAccess
from tests.fixtures import FixtureMixin
from tests.test_medical_proxy_preflight import MedicalFixture
from tests.test_patient_visit_review import VisitReviewFixture
from tests.workspace_client import WorkspaceClient


def browser_for(user):
    browser = WorkspaceClient()
    browser.force_login(user)
    return browser


@override_settings(ADC_REQUIRE_HIGH_PRIVILEGE_MFA=False)
class ProfessionalWorkspaceTests(FixtureMixin, TransactionTestCase):
    def setUp(self):
        self.make_fixture()

    def test_business_cards_follow_operational_priority_and_keep_route_scope(self):
        finance = UserAccount.objects.create_user(username='ux_finance')
        RoleAssignment.objects.create(user=finance, role='FINANCE', scope_kind='CHAIN')
        hq = UserAccount.objects.create_user(username='ux_hq')
        RoleAssignment.objects.create(user=hq, role='HQ', scope_kind='CHAIN')

        finance_page = browser_for(finance).get(reverse('finance_home'))
        self.assertEqual(finance_page.status_code, 200)
        finance_cards = re.findall(r"<section class=['\"]role-card['\"]>\s*<h2>([^<]+)</h2>",
                                   finance_page.content.decode())
        self.assertEqual(finance_cards[:4], ['现金账与独立审核', '日结对账与交接', '更正审核', '季度成本与核对'])
        self.assertEqual(finance_cards[-1], '维护工单与验收')

        hq_page = browser_for(hq).get(reverse('hq_home'))
        self.assertEqual(hq_page.status_code, 200)
        hq_body = hq_page.content.decode().split('<main ', 1)[1]
        self.assertLess(hq_body.index('<h1>总部工作台</h1>'), hq_body.index('<h2>归档办理汇总</h2>'))
        self.assertRegex(hq_body, r'<h2>归档办理汇总</h2>\s*<p>[^<]+</p>\s*<a class="button" href="'
                         + re.escape(reverse('clinical_archive_summary')) + '">')

        manager_page = browser_for(self.manager).get(reverse('manager_home'))
        self.assertEqual(manager_page.status_code, 200)
        manager_body = manager_page.content.decode()
        self.assertLess(manager_body.index('id="business-worklist-heading"'),
                        manager_body.index('<h2>门店运维与权限</h2>'))
        self.assertLess(manager_body.index('<h2>门店运维与权限</h2>'),
                        manager_body.index('<h2>取消时段与改进</h2>'))
        for route, label in [('equipment_cost_queue', '设备费用补正审核'),
                             ('equipment_expenses', '设备费用状态查询')]:
            self.assertContains(manager_page, label)
            self.assertContains(manager_page, reverse(route))

        denied = browser_for(self.front).get(reverse('clinic_module_admin'))
        self.assertEqual(denied.status_code, 403)

    def test_staff_command_panel_advertises_its_keyboard_methods(self):
        page = browser_for(self.front).get(reverse('frontdesk_home'))
        self.assertContains(page, 'aria-describedby="staff-command-hint"')
        self.assertContains(page, '<p id="staff-command-hint">按 <kbd data-command-key>Ctrl+K</kbd> 或 '
                            '<kbd>/</kbd> 唤起。</p>', html=True)
        self.assertContains(page, 'data-command-key', count=2)


@override_settings(ADC_CLINICAL_SYNTHETIC=True, ADC_CLINIC_INSTALLATION='',
                   ADC_REQUIRE_HIGH_PRIVILEGE_MFA=False, ADC_READ_ONLY=False)
class ProfessionalPasswordMenuTests(FixtureMixin, TransactionTestCase):
    def setUp(self):
        self.make_fixture()
        self.password = 'synthetic-ux-old-password'
        self.owner = UserAccount.objects.create_user(username='trial_owner', password=self.password)
        PatientAccess.objects.create(user=self.owner, patient=self.p1)

    def test_read_only_hides_password_change_from_the_employee_and_patient(self):
        staff = browser_for(self.front)
        patient = browser_for(self.owner)
        password_url = reverse('own_password_change')
        for browser, page in [(staff, 'frontdesk_home'), (patient, 'portal_home'), (patient, 'patient_account')]:
            with self.subTest(route=page):
                self.assertContains(browser.get(reverse(page)), password_url)
                with self.settings(ADC_READ_ONLY=True):
                    self.assertNotContains(browser.get(reverse(page)), password_url)

    def test_shared_password_hint_hides_mutation_route_and_post_still_returns_403(self):
        self.front.username = 'trial_front'
        self.front.set_password(self.password)
        self.front.save(update_fields=['username', 'password'])
        database = 'adc_public_trial_professional_test'
        roster = {
            'purpose': 'public-role-trial-v1',
            'database': database,
            'expires_at': (timezone.now() + timedelta(hours=1)).isoformat(),
            'roles': {
                'owner': {'username': self.owner.username, 'password': self.password},
                'front': {'username': self.front.username, 'password': self.password, 'clinic_id': self.a.pk},
            },
        }
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'roster.json'
            path.write_text(json.dumps(roster), encoding='utf-8')
            identity = SimpleNamespace(settings_dict={'NAME': database})
            with (self.settings(ADC_PUBLIC_TRIAL_ROLE_FILE=str(path)),
                  patch('portal.course_roles.connection', identity)):
                for actor, routes in [(self.front, ('frontdesk_home',)),
                                      (self.owner, ('portal_home', 'patient_account'))]:
                    with self.subTest(actor=actor.username):
                        browser = browser_for(actor)
                        password_url = reverse('own_password_change')
                        for route in routes:
                            page = browser.get(reverse(route))
                            self.assertContains(page, '共用体验账号由门店统一维护密码')
                            self.assertNotContains(page, password_url)
                        before = actor.password
                        response = browser.post(password_url, {
                            'old_password': self.password,
                            'new_password1': 'synthetic-ux-replacement-password',
                            'new_password2': 'synthetic-ux-replacement-password',
                        })
                        self.assertEqual(response.status_code, 403)
                        actor.refresh_from_db()
                        self.assertEqual(actor.password, before)
                self.assertFalse(AuditEvent.objects.filter(event_type='OWN_PASSWORD_CHANGED').exists())


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class ProfessionalPlanShortcutTests(VisitReviewFixture, TransactionTestCase):
    def setUp(self):
        self.setup_visit_review()

    def test_owner_has_plan_entry_and_appointment_delegate_is_denied_in_both_channels(self):
        owner = self.web.get(reverse('portal_home'))
        self.assertContains(owner, 'data-plan-shortcut', count=1)
        self.assertContains(owner, reverse('portal_plans'))

        delegate, _, grant = self.create_delegate()
        web = self.web_client(delegate)
        native = self.mini_client(delegate)
        subject = {'subject': f'grant:{grant.pk}'}
        self.assertEqual(web.post(reverse('portal_subjects'), subject).status_code, 302)
        session = native.get(reverse('mini_session')).json()['data']
        selected = native.post(reverse('mini_subject_select'), subject,
                               HTTP_X_CSRFTOKEN=session['csrf_token'], HTTP_X_ADC_WORKSPACE=session['workspace_token'])
        self.assertEqual(selected.status_code, 200)
        self.assertNotContains(web.get(reverse('portal_home')), 'data-plan-shortcut')
        self.assertEqual(web.get(reverse('portal_plans')).status_code, 403)
        self.assertEqual(native.get(reverse('mini_plans')).status_code, 403)


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class ProfessionalMedicalShortcutTests(MedicalFixture, TransactionTestCase):
    def test_selected_medical_proxy_keeps_authorization_home_with_a_scoped_entry(self):
        self.setup_medical()
        case = self.approved_proxy()
        web = browser_for(self.delegate)
        home = reverse('portal_medical_authorizations')
        self.assertNotContains(web.get(home), 'data-plan-shortcut')
        selected = web.post(reverse('portal_subjects'), {'subject': f'medical:{case.pk}'})
        self.assertEqual(selected.status_code, 302)

        self.assertRedirects(web.get(reverse('portal_home')), home, fetch_redirect_response=False)
        page = web.get(home)
        self.assertContains(page, 'data-plan-shortcut', count=1)
        self.assertContains(page, '医疗代理 · 仅限指定医疗事项')
        self.assertNotContains(page, reverse('portal_billing'))
        self.assertEqual(web.get(reverse('portal_plans')).status_code, 200)

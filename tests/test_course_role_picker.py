"""Real PostgreSQL, CSRF and session coverage for public prefill and password failures."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth.hashers import check_password
from django.db import close_old_connections, connection
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.external_identity import issue_local_code
from accounts.external_models import LocalIdentityCode
from accounts.models import UserAccount
from accounts.password_limits import EXPIRY_PREFIX, MESSAGE, PREFIX
from adc_core.rules import RuleError
from assistants.models import UsageBucket
from portal import course_roles
from portal.models import PatientAccess
from tests.fixtures import FixtureMixin
from workspaces.context import SESSION_KEY
from workspaces.models import WorkspaceContext


@override_settings(ADC_CLINICAL_SYNTHETIC=True, ADC_READ_ONLY=False)
class CourseRolePickerTests(FixtureMixin, TransactionTestCase):
    password = 'isolated-course-role-regression'

    def setUp(self):
        self.make_fixture()
        self.front.username = 'trial_front'
        self.manager.username = 'trial_manager'
        self.owner = UserAccount.objects.create_user(username='trial_owner', password=self.password)
        PatientAccess.objects.create(user=self.owner, patient=self.p1)
        for user in (self.front, self.manager):
            user.set_password(self.password)
            user.save(update_fields=['username', 'password'])
        self.browser = self.csrf_client()

    @staticmethod
    def csrf_client():
        browser = Client(enforce_csrf_checks=True)
        browser.get(reverse('login'))
        return browser

    def post(self, route, data, *, browser=None, address='192.0.2.41', **headers):
        browser = self.browser if browser is None else browser
        return browser.post(reverse(route), data, REMOTE_ADDR=address,
                            HTTP_X_CSRFTOKEN=browser.cookies['csrftoken'].value, **headers)

    def role_file(self, directory):
        database = 'adc_public_trial_role_check'
        path = Path(directory) / 'roster.json'
        path.write_text(json.dumps({
            'purpose': 'public-role-trial-v1', 'database': database,
            'expires_at': (timezone.now() + timedelta(hours=1)).isoformat(),
            'roles': {
                'front': {'username': self.front.username, 'password': self.password},
                'manager': {'username': self.manager.username, 'password': self.password},
                'owner': {'username': self.owner.username, 'password': self.password},
            },
        }))
        return path, SimpleNamespace(settings_dict={'NAME': database})

    def trial_roles(self):
        response = self.post('staff_course_role', {'trial': 'public'})
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, self.password)
        return [role['id'] for role in response.json()['data']['roles']]

    def test_csrf_protected_prefill_keeps_existing_staff_context(self):
        logged_in = self.post('login', {'username': self.front.username, 'password': self.password})
        self.assertEqual(logged_in.status_code, 302)
        before_session = dict(self.browser.session)
        before_key = self.browser.session.session_key
        before = WorkspaceContext.objects.values().get(pk=before_session[SESSION_KEY])
        self.assertEqual(before['role'], 'FRONT_DESK')
        with TemporaryDirectory() as directory:
            path, identity = self.role_file(directory)
            with override_settings(ADC_PUBLIC_TRIAL_ROLE_FILE=str(path)), patch('portal.course_roles.connection', identity):
                self.assertEqual(self.browser.post(reverse('staff_course_role'), {'trial': 'public'}).status_code, 403)
                response = self.post('staff_course_role', {'trial': 'public', 'role': 'manager'})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response['Cache-Control'], 'no-store')
                self.assertEqual(response.json()['data']['username'], self.manager.username)
                native = self.post('mini_course_role', {'trial': 'public', 'role': 'owner'})
                self.assertEqual(native.status_code, 200)
                self.assertEqual(native.json()['data']['username'], self.owner.username)
                denied = self.post('mini_course_role', {'trial': 'public', 'role': 'manager'})
                self.assertEqual(denied.status_code, 404)
                self.assertEqual(denied.json()['code'], 'COURSE_UNAVAILABLE')
        self.assertEqual(dict(self.browser.session), before_session)
        self.assertEqual(self.browser.session.session_key, before_key)
        self.assertEqual(WorkspaceContext.objects.values().get(pk=before['id']), before)

    def test_csrf_protected_prefill_keeps_existing_patient_context(self):
        logged_in = self.post('mini_login', {'username': self.owner.username, 'password': self.password})
        self.assertEqual(logged_in.status_code, 200)
        self.assertTrue(logged_in.json()['data']['authenticated'])
        before_session = dict(self.browser.session)
        before_key = self.browser.session.session_key
        before = WorkspaceContext.objects.values().get(pk=before_session[SESSION_KEY])
        self.assertEqual(before['role'], 'PATIENT')
        with TemporaryDirectory() as directory:
            path, identity = self.role_file(directory)
            with override_settings(ADC_PUBLIC_TRIAL_ROLE_FILE=str(path)), patch('portal.course_roles.connection', identity):
                native_payload = {'trial': 'public', 'role': 'owner'}
                denied = self.browser.post(reverse('mini_course_role'), native_payload)
                self.assertEqual(denied.status_code, 403)
                for route, role, user in (
                    ('mini_course_role', 'owner', self.owner),
                    ('staff_course_role', 'front', self.front),
                ):
                    with self.subTest(route=route):
                        response = self.post(route, {'trial': 'public', 'role': role})
                        self.assertEqual(response.status_code, 200)
                        self.assertEqual(response.json()['data']['username'], user.username)
        self.assertEqual(dict(self.browser.session), before_session)
        self.assertEqual(self.browser.session.session_key, before_key)
        self.assertEqual(WorkspaceContext.objects.values().get(pk=before['id']), before)

    def test_public_listing_reuses_checks_and_hides_a_rotated_password(self):
        with TemporaryDirectory() as directory:
            path, identity = self.role_file(directory)
            with override_settings(ADC_PUBLIC_TRIAL_ROLE_FILE=str(path)), patch('portal.course_roles.connection', identity), \
                 patch.object(course_roles, '_password_results', course_roles.OrderedDict()) as cache, \
                 patch('portal.course_roles.check_password', wraps=check_password) as verify:
                self.assertEqual(self.trial_roles(), ['front', 'manager'])
                self.assertEqual(self.trial_roles(), ['front', 'manager'])
                self.assertEqual(verify.call_count, 2)
                self.assertTrue(all(isinstance(value, bool) for value in cache.values()))
                self.assertNotIn(self.password, repr(cache))
                self.front.set_password('different-operator-password')
                self.front.save(update_fields=['password'])
                self.assertEqual(self.trial_roles(), ['manager'])
                pick = self.post('staff_course_role', {'trial': 'public', 'role': 'front'})
                self.assertEqual(pick.status_code, 404)
                self.assertEqual(verify.call_count, 3)

    def test_invalid_csrf_does_not_consume_budget_and_channels_share_it(self):
        wrong = {'username': self.front.username, 'password': 'wrong-password'}
        self.assertEqual(self.browser.post(reverse('login'), wrong).status_code, 403)
        self.assertFalse(UsageBucket.objects.filter(key__startswith=PREFIX).exists())
        for route in ('login', 'portal_login', 'mini_login') * 3:
            self.assertEqual(self.post(route, wrong).status_code, 401 if route == 'mini_login' else 200)
        tenth = self.post('mini_login', wrong)
        self.assertEqual(tenth.status_code, 429)
        self.assertEqual(tenth.json()['code'], 'LOGIN_THROTTLED')
        self.assertIn(int(tenth['Retry-After']), range(1, 601))
        with patch('django.contrib.auth.forms.authenticate', side_effect=AssertionError('blocked before hash')):
            blocked = self.post('portal_login', wrong)
        self.assertEqual(blocked.status_code, 429)
        self.assertTemplateUsed(blocked, 'workspaces/error.html')
        self.assertContains(blocked, MESSAGE, status_code=429)
        self.assertIn('no-store', blocked['Cache-Control'])
        self.assertIn(int(blocked['Retry-After']), range(1, 601))
        self.assertNotContains(blocked, self.front.username, status_code=429)
        self.assertEqual(self.post('login', wrong, address='192.0.2.42').status_code, 200)
        self.assertEqual(self.post('mini_login', wrong | {'username': self.manager.username}).status_code, 401)

    @override_settings(SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https'))
    def test_public_peer_uses_its_own_address(self):
        wrong = {'username': self.owner.username, 'password': 'wrong-password'}
        for attempt in range(10):
            response = self.post('mini_login', wrong, address='11.0.0.41',
                                 HTTP_X_ADC_CLIENT_IP=f'11.0.1.{attempt + 1}')
            self.assertEqual(response.status_code, 429 if attempt == 9 else 401)
        self.assertEqual(self.post('mini_login', wrong, address='11.0.0.42').status_code, 401)

    @override_settings(SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https'))
    def test_private_proxy_passes_client_address(self):
        wrong = {'username': self.owner.username, 'password': 'wrong-password'}
        for _ in range(9):
            response = self.post('mini_login', wrong, address='10.24.0.1', HTTP_X_ADC_CLIENT_IP='11.0.0.41')
            self.assertEqual(response.status_code, 401)
        limited = self.post('mini_login', wrong, address='10.24.0.2', HTTP_X_ADC_CLIENT_IP='11.0.0.41')
        self.assertEqual(limited.status_code, 429)
        distinct = self.post('mini_login', wrong, address='10.24.0.1', HTTP_X_ADC_CLIENT_IP='11.0.0.42')
        self.assertEqual(distinct.status_code, 401)

    @override_settings(SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https'))
    def test_ipv4_mapped_addresses_share_ipv4_budget(self):
        wrong = {'username': self.owner.username, 'password': 'wrong-password'}
        for _ in range(8):
            self.assertEqual(self.post('mini_login', wrong, address='11.0.0.41').status_code, 401)
        direct = self.post('mini_login', wrong, address='::ffff:11.0.0.41', HTTP_X_ADC_CLIENT_IP='11.0.0.42')
        self.assertEqual(direct.status_code, 401)
        proxied = self.post('mini_login', wrong, address='::ffff:10.24.0.1', HTTP_X_ADC_CLIENT_IP='::ffff:11.0.0.41')
        self.assertEqual(proxied.status_code, 429)

    @override_settings(ADC_PATIENT_AUTH_MODE='demo', ADC_PATIENT_IDENTITY_PROVIDER='local')
    def test_local_identity_password_routes_share_normal_login_budget(self):
        code, _ = issue_local_code(subject='local-budget-verification')
        wrong = {'username': self.owner.username, 'password': 'wrong-password'}
        payload = wrong | {'code': code, 'confirmed': 'on'}
        for route, status in (('patient_local_login', 200), ('mini_account_local_login', 401), ('mini_login', 401)) * 3:
            response = self.post(route, wrong if route == 'mini_login' else payload)
            self.assertEqual(response.status_code, status)
        native = self.post('mini_account_local_login', payload)
        self.assertEqual(native.status_code, 429)
        self.assertEqual(native.json()['code'], 'LOGIN_THROTTLED')
        web = self.post('patient_local_login', payload)
        self.assertEqual(web.status_code, 429)
        self.assertTemplateUsed(web, 'workspaces/error.html')
        self.assertIsNone(LocalIdentityCode.objects.get(identity__subject='local-budget-verification').consumed_at)

    def test_wechat_provider_runs_outside_password_transaction(self):
        def network_boundary(code, kind):
            self.assertFalse(connection.in_atomic_block)
            raise RuleError('微信凭证未通过。')

        with patch('portal.auth_views.auth_providers.wechat_subject', side_effect=network_boundary) as provider:
            response = self.post('mini_wechat_login', {'code': 'test-provider-code', 'confirmed': 'on',
                                                       'username': self.owner.username, 'password': self.password})
        provider.assert_called_once_with('test-provider-code', 'MINI')
        self.assertEqual(response.status_code, 409)
        self.assertFalse(UsageBucket.objects.filter(key__startswith=PREFIX).exists())

    def test_budget_expires_and_success_clears_prior_failures(self):
        wrong = {'username': self.front.username, 'password': 'wrong-password'}
        right = wrong | {'password': self.password}
        instant = timezone.now()
        with patch('accounts.password_limits.timezone.now', return_value=instant):
            self.assertEqual(self.post('login', wrong).status_code, 200)
            for _ in range(9):
                self.post('mini_login', wrong)
            self.assertEqual(self.post('login', right).status_code, 429)
        with patch('accounts.password_limits.timezone.now', return_value=instant + timedelta(seconds=600)):
            self.assertEqual(self.post('login', wrong).status_code, 200)
            self.assertEqual(self.post('login', right).status_code, 302)
        self.assertFalse(UsageBucket.objects.filter(key__startswith=PREFIX).exists())

    def test_expiry_sweep_retires_another_scope_and_keeps_other_namespaces(self):
        instant = timezone.now()
        old = {'username': self.owner.username, 'password': 'wrong-password'}
        current = {'username': self.front.username, 'password': 'wrong-password'}
        unrelated = UsageBucket.objects.create(key='unrelated-usage', used=3)
        with patch('accounts.password_limits.timezone.now', return_value=instant - timedelta(seconds=600)):
            self.assertEqual(self.post('mini_login', old).status_code, 401)
        expired = UsageBucket.objects.get(key__startswith=PREFIX)
        pointer = UsageBucket.objects.get(key__startswith=EXPIRY_PREFIX)
        self.assertEqual(len(expired.key), 68)
        with patch('accounts.password_limits.timezone.now', return_value=instant):
            self.assertEqual(self.post('mini_login', current).status_code, 401)
        self.assertFalse(UsageBucket.objects.filter(pk__in=[expired.pk, pointer.pk]).exists())
        self.assertEqual(UsageBucket.objects.get(pk=unrelated.pk).used, 3)
        self.assertEqual(UsageBucket.objects.filter(key__startswith=PREFIX).count(), 1)
        self.assertEqual(UsageBucket.objects.filter(key__startswith=EXPIRY_PREFIX).count(), 1)

    def test_concurrent_attempts_do_not_overrun_the_budget(self):
        wrong = {'username': self.front.username, 'password': 'wrong-password'}
        for _ in range(8):
            self.assertEqual(self.post('mini_login', wrong).status_code, 401)
        gate = Barrier(3, timeout=10)

        def send():
            close_old_connections()
            try:
                browser = self.csrf_client()
                gate.wait()
                return self.post('mini_login', wrong, browser=browser).status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=3) as pool:
            futures = [pool.submit(send) for _ in range(3)]
            self.assertEqual(sorted(future.result(timeout=15) for future in futures), [401, 429, 429])
        self.assertEqual(sum(UsageBucket.objects.filter(key__startswith=PREFIX).values_list('used', flat=True)), 10)

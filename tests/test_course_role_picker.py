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
from django.db import close_old_connections
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserAccount
from accounts.password_limits import PREFIX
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
        self.assertNotContains(blocked, self.front.username, status_code=429)
        self.assertEqual(self.post('login', wrong, address='192.0.2.42').status_code, 200)
        self.assertEqual(self.post('mini_login', wrong | {'username': self.manager.username}).status_code, 401)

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

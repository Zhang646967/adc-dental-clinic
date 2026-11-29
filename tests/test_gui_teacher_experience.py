"""PostgreSQL and HTTP checks of the isolated teacher session entry."""
from datetime import timedelta
from hashlib import sha256
import json
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import SESSION_KEY as AUTH_SESSION_KEY
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts import mfa_crypto
from accounts.models import MfaRecoveryCode, RoleAssignment, TotpCredential, UserAccount
from accounts.sessions import MFA_EPOCH_KEY
from assistants.models import UsageBucket
from care.models import AuditEvent
from clinical.prescription_models import PrescriptionDuty
from portal.models import PatientAccess, PatientAppointmentGrant, PatientRelationship
from supplies.models import NursingDuty
from tests.fixtures import FixtureMixin
from workspaces.context import SESSION_KEY, token_for
from workspaces.models import WorkspaceContext
from workspaces.rules import ROLES


@override_settings(ADC_CLINICAL_SYNTHETIC=True, ADC_CLINIC_INSTALLATION='', ADC_READ_ONLY=False,
                   ADC_REQUIRE_HIGH_PRIVILEGE_MFA=False, ADC_PRESCRIPTION_REHEARSAL=True,
                   ADC_DISPENSING_REHEARSAL=True, ADC_STOCK_REHEARSAL=True,
                   ADC_PUBLIC_TRIAL_ROLE_FILE='', ADC_COURSE_ROLE_FILE='')
class TeacherExperienceTests(FixtureMixin, TransactionTestCase):
    def setUp(self):
        self.make_fixture()
        self.password = secrets.token_urlsafe(25)
        self.browser = Client(enforce_csrf_checks=True)
        self.browser.get(reverse('login'))
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.file = Path(self.folder.name) / 'roster.json'
        self.users = {
            'front': self.front, 'manager': self.manager,
            'dentist': self.account('dentist', 'DENTIST', 'SELF_DENTIST', dentist=self.d1),
            'pharmacist': self.account('pharmacist', 'PHARMACIST', 'CLINIC', clinic=self.a),
            'nurse': self.account('nurse', 'NURSE', 'CLINIC', clinic=self.a),
            'finance': self.account('finance', 'FINANCE', 'CHAIN'),
            'hq': self.account('hq', 'HQ', 'CHAIN'),
            'technical': self.account('technical', 'SYSADMIN', 'TECHNICAL'),
            'manager_review': self.account('manager_review', 'MANAGER', 'CLINIC', clinic=self.a),
            'finance_review': self.account('finance_review', 'FINANCE', 'CHAIN'),
            'owner': self.account('owner'),
            'delegate': self.account('delegate'),
        }
        for key in ('front', 'manager'):
            user = self.users[key]
            user.username = 'trial_' + key
            user.set_password(self.password)
            user.save(update_fields=['username', 'password'])
        now = timezone.now()
        duties = dict(clinic=self.a, reference='G5-ISOLATED', valid_from=now - timedelta(days=1),
                      valid_until=now + timedelta(days=1))
        for kind in ('REVIEW', 'DISPENSE'):
            PrescriptionDuty.objects.create(user=self.users['pharmacist'], kind=kind, **duties)
        NursingDuty.objects.create(user=self.users['nurse'], kind='EXECUTE', **duties)
        PatientAccess.objects.create(user=self.users['owner'], patient=self.p1)
        relation = PatientRelationship.objects.create(
            clinic=self.b, patient=self.p2, related_name='课程家属', kind='DELEGATE',
            delegate_user=self.users['delegate'], state='VERIFIED', created_by=self.front)
        self.patient_grant = PatientAppointmentGrant.objects.create(
            relationship=relation, valid_from=duties['valid_from'], valid_until=duties['valid_until'],
            created_by=self.front)
        self.roster = dict(purpose='course-role-experience-v1', database='adc_rc_demo',
                           expires_at=(now + timedelta(hours=1)).isoformat(), roles={
                               key: dict(username=user.username, password=self.password)
                               for key, user in self.users.items()
                           })
        self.roster['roles']['front']['clinic_id'] = self.b.pk
        self.write_roster()
        self.course_identity = SimpleNamespace(settings_dict={'NAME': self.roster['database']})

    def account(self, key, role=None, scope=None, *, clinic=None, dentist=None):
        user = UserAccount.objects.create_user(username='trial_' + key, password=self.password, dentist=dentist)
        if role:
            RoleAssignment.objects.create(user=user, role=role, scope_kind=scope, clinic=clinic)
        return user

    def write_roster(self):
        self.file.write_text(json.dumps(self.roster), encoding='utf-8')
        self.file.chmod(0o600)

    def enabled(self):
        config = override_settings(ADC_COURSE_ROLE_FILE=str(self.file))
        config.enable()
        self.addCleanup(config.disable)
        connection = patch('portal.course_roles.connection', self.course_identity)
        connection.start()
        self.addCleanup(connection.stop)

    def post(self, route='course_experience_login', data=None, *, browser=None):
        browser = self.browser if browser is None else browser
        return browser.post(reverse(route), data or {},
                            HTTP_X_CSRFTOKEN=browser.cookies['csrftoken'].value, REMOTE_ADDR='192.0.2.79')

    def enter(self, key, *, browser=None):
        return self.post(data={'role_key': key}, browser=browser)

    def assert_hidden(self):
        endpoint = reverse('course_experience_login')
        for route in ('public_home', 'system_entry', 'login', 'portal_login'):
            response = self.browser.get(reverse(route), {'course_role': 'front'})
            self.assertNotContains(response, endpoint)
            self.assertNotContains(response, 'data-course-role-picker')
            self.assertNotContains(response, self.password)
        self.assertEqual(self.enter('front').status_code, 404)
        self.assertEqual(self.browser.post(endpoint, {'role_key': 'front'}).status_code, 404)
        staff = self.post('login', {'username': self.front.username, 'password': self.password})
        self.assertRedirects(staff, reverse('frontdesk_home'), fetch_redirect_response=False)
        self.assertNotContains(self.browser.get(reverse('frontdesk_home')), endpoint)

    def test_no_roster_and_clinic_installation_have_no_public_or_staff_entry(self):
        self.assert_hidden()
        self.enabled()
        with override_settings(ADC_CLINIC_INSTALLATION='clinic-review'):
            self.assert_hidden()
        with override_settings(ADC_CLINICAL_SYNTHETIC=False):
            self.assert_hidden()

    def test_expired_or_unprotected_roster_fails_closed_and_invitation_is_not_a_public_gate(self):
        self.enabled()
        for expired in (True, False):
            self.roster['expires_at'] = (timezone.now() + timedelta(hours=(-1 if expired else 1))).isoformat()
            self.write_roster()
            if not expired:
                self.file.chmod(0o644)
            self.assertEqual(self.enter('front').status_code, 404)
        invite = secrets.token_urlsafe(32)
        self.roster['invite_sha256'] = sha256(invite.encode()).hexdigest()
        self.write_roster()
        self.assertEqual(self.enter('front').status_code, 404)
        self.assertEqual(self.post('staff_course_role', {'invite': invite, 'role': 'front'}).status_code, 200)

    def test_method_csrf_and_forged_keys_do_not_open_a_session(self):
        self.enabled()
        endpoint = reverse('course_experience_login')
        self.assertEqual(self.browser.get(endpoint).status_code, 405)
        self.assertEqual(self.browser.post(endpoint, {'role_key': 'front'}).status_code, 403)
        self.assertEqual(self.enter('SYSADMIN').status_code, 404)
        self.assertEqual(self.post(data={'role_key': 'front', 'username': 'trial_technical'}).status_code, 400)
        self.assertNotIn(SESSION_KEY, self.browser.session)
        self.assertFalse(AuditEvent.objects.filter(event_type='COURSE_EXPERIENCE_LOGIN').exists())

    def test_activation_denial_after_authentication_closes_the_target_session(self):
        self.enabled()
        with patch('portal.course_roles.begin_login_workspace', side_effect=PermissionDenied):
            self.assertEqual(self.enter('front').status_code, 404)
        self.assertNotIn(AUTH_SESSION_KEY, self.browser.session)
        self.assertNotIn(SESSION_KEY, self.browser.session)
        self.assertFalse(AuditEvent.objects.filter(event_type='COURSE_EXPERIENCE_LOGIN').exists())

    def test_nine_roles_use_normal_authentication_and_exact_workspace_routes(self):
        self.enabled()
        expectations = {
            'front': 'FRONT_DESK', 'dentist': 'DENTIST', 'pharmacist': 'PHARMACIST', 'nurse': 'NURSE',
            'manager': 'MANAGER', 'finance': 'FINANCE', 'hq': 'HQ', 'technical': 'SYSADMIN', 'owner': 'PATIENT',
        }
        for key, role in expectations.items():
            with self.subTest(key=key):
                response = self.enter(key)
                self.assertRedirects(response, reverse(ROLES[role][1]), fetch_redirect_response=False)
                self.assertEqual(int(self.browser.session[AUTH_SESSION_KEY]), self.users[key].pk)
                ctx = WorkspaceContext.objects.get(pk=self.browser.session[SESSION_KEY])
                self.assertEqual(ctx.role, role)
                expected_clinic = self.b.pk if key == 'front' else self.a.pk if key in ('manager', 'pharmacist', 'nurse') else None
                self.assertEqual(ctx.clinic_id, expected_clinic)
                self.assertEqual(self.browser.get(response.url).status_code, 200)
        self.assertEqual(AuditEvent.objects.filter(event_type='COURSE_EXPERIENCE_LOGIN', visit=None).count(), 9)

    def test_switch_clears_only_this_session_workspace_including_the_selected_delegate(self):
        self.enabled()
        self.assertEqual(self.enter('delegate').status_code, 302)
        old = WorkspaceContext.objects.get(pk=self.browser.session[SESSION_KEY])
        selected = self.post('portal_subjects',
            {'subject': f'grant:{self.patient_grant.pk}', 'workspace_token': token_for(old)})
        self.assertEqual(selected.status_code, 302, selected.content.decode())
        old.refresh_from_db()
        self.assertEqual(old.patient_grant_id, self.patient_grant.pk)
        key = self.browser.session.session_key
        elsewhere = Client(enforce_csrf_checks=True)
        elsewhere.get(reverse('login'))
        self.assertEqual(self.enter('delegate', browser=elsewhere).status_code, 302)
        other = elsewhere.session[SESSION_KEY]
        session = self.browser.session
        session['adc_guide'] = {'fixture': True}
        session['adc_booking_intent'] = {'fixture': True}
        session.save()
        self.assertEqual(self.enter('front').status_code, 302)
        old.refresh_from_db()
        self.assertEqual((old.role, old.clinic_id, old.patient_grant_id, old.medical_proxy_id), ('', None, None, None))
        self.assertFalse(Session.objects.filter(pk=key).exists())
        for field in ('adc_guide', 'adc_booking_intent'):
            self.assertNotIn(field, self.browser.session)
        self.assertEqual(WorkspaceContext.objects.get(pk=other).role, 'PATIENT')
        self.assertEqual(WorkspaceContext.objects.get(pk=self.browser.session[SESSION_KEY]).clinic_id, self.b.pk)

    def test_mfa_policy_is_preserved_and_formal_context_access_is_denied_until_verified(self):
        self.enabled()
        with override_settings(ADC_REQUIRE_HIGH_PRIVILEGE_MFA=True):
            self.assertRedirects(self.enter('technical'), reverse('mfa_enroll'), fetch_redirect_response=False)
            self.assertNotIn(SESSION_KEY, self.browser.session)
        manager = self.manager
        factor = TotpCredential.objects.create(user=manager, is_active=True,
            encrypted_secret=mfa_crypto.encrypt_secret(secrets.token_bytes(mfa_crypto.SECRET_BYTES), manager.pk))
        code = mfa_crypto.make_recovery_code()
        MfaRecoveryCode.objects.create(credential=factor, salted_hash=mfa_crypto.recovery_hash(code))
        self.assertRedirects(self.enter('manager'), reverse('mfa_verify'), fetch_redirect_response=False)
        self.assertNotIn(SESSION_KEY, self.browser.session)
        self.assertNotIn(MFA_EPOCH_KEY, self.browser.session)
        self.assertRedirects(self.browser.get(reverse('manager_home')), reverse('mfa_verify'), fetch_redirect_response=False)
        self.assertRedirects(self.post('mfa_verify', {'password': self.password, 'code': code}),
                             reverse('manager_home'), fetch_redirect_response=False)
        self.assertEqual(WorkspaceContext.objects.get(pk=self.browser.session[SESSION_KEY]).clinic_id, self.a.pk)

    def test_stale_runtime_credential_shares_the_password_failure_budget(self):
        self.enabled()
        self.roster['roles']['front']['password'] = secrets.token_urlsafe(25)
        self.write_roster()
        for _ in range(8):
            self.assertEqual(self.enter('front').status_code, 404)
        self.assertEqual(self.post('mini_login', {
            'username': self.front.username, 'password': self.roster['roles']['front']['password'],
        }).status_code, 401)
        self.assertEqual(self.enter('front').status_code, 429)
        self.assertTrue(UsageBucket.objects.filter(key__startswith='pwd:v1:').exists())
        self.roster['roles']['front']['password'] = self.password
        self.write_roster()
        self.assertEqual(self.enter('front').status_code, 429)
        self.assertNotIn(AUTH_SESSION_KEY, self.browser.session)

    def test_exact_login_prefill_and_public_matrix_never_embed_password(self):
        self.enabled()
        for route in ('public_home', 'system_entry'):
            page = self.browser.get(reverse(route))
            for key in self.users:
                self.assertContains(page, 'course_role=' + key)
            self.assertContains(page, '双人复核体验账号')
            self.assertNotContains(page, self.password)
        for route, key, endpoint in (('login', 'front', 'staff_course_role'), ('portal_login', 'owner', 'mini_course_role')):
            page = self.browser.get(reverse(route), {'course_role': key})
            self.assertContains(page, 'data-course-role-choice="' + key + '"')
            self.assertNotContains(page, self.password)
            self.assertNotIn(AUTH_SESSION_KEY, self.browser.session)
            fill = self.post(endpoint, {'trial': 'public', 'role': key})
            self.assertEqual(fill.status_code, 200)
            self.assertEqual(fill.json()['data'], {'username': self.users[key].username, 'password': self.password})
            self.assertIn('no-store', fill['Cache-Control'])
            self.assertNotIn(AUTH_SESSION_KEY, self.browser.session)

    def test_read_only_role_switch_allows_browsing_but_not_business_mutation(self):
        self.enabled()
        with override_settings(ADC_READ_ONLY=True):
            self.assertEqual(self.enter('owner').status_code, 302)
            self.assertEqual(self.browser.get(reverse('portal_home')).status_code, 200)
            self.assertEqual(self.enter('front').status_code, 302)
            self.assertEqual(self.browser.get(reverse('frontdesk_home')).status_code, 200)
            ctx = WorkspaceContext.objects.get(pk=self.browser.session[SESSION_KEY])
            denied = self.post('visit_create', {'workspace_token': token_for(ctx)})
            self.assertEqual(denied.status_code, 403)

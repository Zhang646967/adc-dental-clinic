"""Real PostgreSQL coverage of same-account session revocation across channels."""
from unittest.mock import patch

from django.contrib.auth import SESSION_KEY as AUTH_USER_KEY
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse

from accounts import auth_providers, governance
from accounts.external_models import ExternalIdentity
from accounts.models import RoleAssignment, UserAccount
from accounts.sessions import EPOCH_KEY
from adc_core.rules import RuleError
from care.models import AuditEvent
from portal.models import PatientAccess
from tests.fixtures import FixtureMixin
from workspaces.context import SESSION_KEY, check_token, token_for
from workspaces.models import WorkspaceContext


@override_settings(ADC_REQUIRE_HIGH_PRIVILEGE_MFA=False, ADC_READ_ONLY=False)
class SessionEpochTests(FixtureMixin, TransactionTestCase):
    old_password = 'test-only-pass-123'
    new_password = 'Iridium-New!638519-Account'
    operator_password = 'test-only-pass-abc'
    reason = '核对账号安全事件并结束其他设备会话'

    def setUp(self):
        self.make_fixture()
        self.target = self.front
        PatientAccess.objects.create(user=self.target, patient=self.p1)

    def post(self, client, name, data, *, args=None, **headers):
        return client.post(reverse(name, args=args), data,
                           HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value, **headers)

    def sign_in(self, name, *, user=None, password=None):
        client = Client(enforce_csrf_checks=True)
        client.get(reverse('mini_session' if name == 'mini_login' else name))
        user = user or self.target
        response = self.post(client, name, {'username': user.username, 'password': password or self.old_password})
        self.assertEqual(response.status_code, 200 if name == 'mini_login' else 302)
        if name == 'mini_login':
            self.assertTrue(response.json()['data']['authenticated'])
        self.assertEqual(client.session[AUTH_USER_KEY], str(user.pk))
        self.assertEqual(client.session[EPOCH_KEY], UserAccount.objects.get(pk=user.pk).session_epoch)
        return client

    def context(self, client):
        return WorkspaceContext.objects.get(pk=client.session[SESSION_KEY])

    def all_channels(self):
        clients = {
            'staff': self.sign_in('login'),
            'patient': self.sign_in('portal_login'),
            'native': self.sign_in('mini_login'),
        }
        contexts = {key: self.context(client) for key, client in clients.items()}
        self.assertEqual(len({ctx.pk for ctx in contexts.values()}), len(contexts))
        self.assertEqual([contexts[c].role for c in clients], ['FRONT_DESK', 'PATIENT', 'PATIENT'])
        return clients, contexts

    def govern(self, action, *, target=None, token=None, **fields):
        target = target or self.target
        return governance.change_account(actor=self.tech, target_id=target.pk,
            token=token or governance.target_token(self.tech, target), action=action,
            operator_password=self.operator_password, reason=self.reason, **fields)

    def assert_all_channels_revoked(self, clients, contexts, *, before, retained=()):
        self.target.refresh_from_db()
        self.assertEqual(self.target.session_epoch, before + 1)
        for lane, ctx in contexts.items():
            with self.subTest(channel=lane):
                old_token, old_revision = token_for(ctx), ctx.revision
                ctx.refresh_from_db()
                self.assertGreater(ctx.revision, old_revision)
                self.assertFalse(check_token(ctx, old_token))
                if lane in retained:
                    continue
                client = clients[lane]
                if lane == 'native':
                    response = self.post(client, 'mini_book_result', {}, HTTP_X_ADC_WORKSPACE=old_token)
                    self.assertEqual(response.status_code, 401)
                    self.assertFalse(response.json()['ok'])
                    self.assertFalse(client.get(reverse('mini_session')).json()['data']['authenticated'])
                else:
                    response = client.get(reverse('frontdesk_home' if lane == 'staff' else 'portal_home'))
                    self.assertIn(response.status_code, (302, 401, 403))
                self.assertNotIn(AUTH_USER_KEY, client.session)

    def test_force_logout_preview_csrf_confirmation_and_replay(self):
        clients, contexts = self.all_channels()
        before = self.target.session_epoch
        admin = self.sign_in('login', user=self.tech, password=self.operator_password)
        path = reverse('account_manage_change', args=[self.target.pk, 'force_logout'])
        self.assertContains(admin.get(reverse('account_manage_detail', args=[self.target.pk])), '强制下线')
        preview = admin.get(path)
        self.assertContains(preview, '强制下线')
        payload = {'workspace_token': token_for(self.context(admin)), 'operator_password': self.operator_password,
                   'target_token': preview.context['form']['target_token'].value(), 'reason': self.reason}
        confirmed = {**payload, 'confirmed': 'on'}
        self.assertEqual(admin.post(path, confirmed).status_code, 403)
        self.assertEqual(admin.post(path, payload, HTTP_X_CSRFTOKEN=admin.cookies['csrftoken'].value).status_code, 200)
        self.assertEqual(admin.post(path, {**confirmed, 'operator_password': 'invalid-password'},
                                    HTTP_X_CSRFTOKEN=admin.cookies['csrftoken'].value).status_code, 200)
        with override_settings(ADC_READ_ONLY=True):
            response = self.post(admin, 'account_manage_change', confirmed, args=[self.target.pk, 'force_logout'])
            self.assertEqual(response.status_code, 403)
        self.target.refresh_from_db()
        self.assertEqual(self.target.session_epoch, before)
        action = self.post(admin, 'account_manage_change', confirmed, args=[self.target.pk, 'force_logout'])
        self.assertEqual(action.status_code, 302)
        self.assert_all_channels_revoked(clients, contexts, before=before)
        self.assertTrue(self.target.check_password(self.old_password))
        self.assertTrue(self.target.is_active)
        replay = self.post(admin, 'account_manage_change', confirmed, args=[self.target.pk, 'force_logout'])
        self.assertEqual(replay.status_code, 200)
        self.target.refresh_from_db()
        self.assertEqual(self.target.session_epoch, before + 1)
        self.assertEqual(AuditEvent.objects.filter(event_type='ACCOUNT_GOVERNED',
            subject_key=str(self.target.pk), change_summary__action='force_logout').count(), 1)
        self.sign_in('mini_login')

    def test_force_logout_rejects_self_and_protected_technical_accounts(self):
        technical = UserAccount.objects.create_user(username='isolated-technical')
        RoleAssignment.objects.create(user=technical, role='SYSADMIN', scope_kind='TECHNICAL')
        superuser = UserAccount.objects.create_user(username='isolated-superuser', is_superuser=True)
        for target in (self.tech, technical, superuser):
            with self.subTest(target=target.pk), self.assertRaises(PermissionDenied):
                self.govern('force_logout', target=target)
        self.assertFalse(AuditEvent.objects.filter(change_summary__action='force_logout').exists())

    def test_admin_password_reset_revokes_all_channels_without_reviving_context(self):
        clients, contexts = self.all_channels()
        before = self.target.session_epoch
        old_native_token = token_for(contexts['native'])
        self.govern('reset_password', new_password=self.new_password)
        self.assert_all_channels_revoked(clients, contexts, before=before)
        fresh_native = self.sign_in('mini_login', password=self.new_password)
        response = self.post(fresh_native, 'mini_book_result', {}, HTTP_X_ADC_WORKSPACE=old_native_token)
        self.assertEqual(response.status_code, 409)

    def test_normal_disabling_revokes_all_channels_even_after_reenable(self):
        clients, contexts = self.all_channels()
        before = self.target.session_epoch
        self.target = self.govern('disable')
        self.assertFalse(self.target.is_active)
        # An untouched stale cookie must not resume after the authorized re-enable.
        self.govern('enable')
        self.assert_all_channels_revoked(clients, contexts, before=before)
        self.assertTrue(self.target.is_active)

    def test_emergency_suspension_revokes_without_reading_or_rewriting_business_work(self):
        clients, contexts = self.all_channels()
        before = self.target.session_epoch
        account_link = PatientAccess.objects.values().get(user=self.target)
        grants = list(RoleAssignment.objects.filter(user=self.target).order_by('pk').values())
        with patch('accounts.governance.pending_work', side_effect=AssertionError('emergency queried pending work')):
            self.govern('security_suspend')
        self.assert_all_channels_revoked(clients, contexts, before=before)
        self.assertFalse(self.target.is_active)
        self.assertFalse(self.target.has_usable_password())
        self.assertEqual(PatientAccess.objects.values().get(user=self.target), account_link)
        self.assertEqual(list(RoleAssignment.objects.filter(user=self.target).order_by('pk').values()), grants)

    def test_own_password_change_retains_current_channel_and_revokes_all_other_devices(self):
        clients, contexts = self.all_channels()
        before = self.target.session_epoch
        current = clients['patient']
        response = self.post(current, 'own_password_change', {
            'old_password': self.old_password, 'new_password1': self.new_password, 'new_password2': self.new_password,
            'workspace_token': token_for(contexts['patient']),
        })
        self.assertEqual(response.status_code, 302)
        self.assert_all_channels_revoked(clients, contexts, before=before, retained={'patient'})
        self.assertTrue(self.target.check_password(self.new_password))
        self.assertEqual(current.session[AUTH_USER_KEY], str(self.target.pk))
        self.assertEqual(current.session[EPOCH_KEY], self.target.session_epoch)
        self.assertEqual(current.get(reverse('portal_home')).status_code, 200)

    @override_settings(ADC_PATIENT_AUTH_MODE='live', ADC_PATIENT_IDENTITY_PROVIDER='disabled',
        ADC_SMS_PROVIDER='disabled', ADC_WECHAT_MINI_APP_ID='wx-isolated-epoch',
        ADC_WECHAT_MINI_APP_SECRET='isolated-not-a-provider-secret', ADC_WECHAT_QR_ENABLED=True)
    def test_wechat_and_qr_sessions_also_record_epoch_and_are_revoked(self):
        app_id, subject = 'wx-isolated-epoch', 'isolated-epoch-subject'
        ExternalIdentity.objects.create(user=self.target, provider='WECHAT_MINI', app_id=app_id, subject=subject)
        native = Client(enforce_csrf_checks=True)
        native.get(reverse('mini_session'))
        with patch.object(auth_providers, 'wechat_subject', return_value=('WECHAT_MINI', app_id, subject)):
            login = self.post(native, 'mini_wechat_login', {'code': 'isolated-wechat-code', 'confirmed': 'on'})
        self.assertEqual(login.status_code, 200)
        self.assertTrue(login.json()['data']['authenticated'])
        self.assertEqual(native.session[EPOCH_KEY], self.target.session_epoch)

        browser = Client(enforce_csrf_checks=True)
        browser.get(reverse('portal_login'))
        with patch.object(auth_providers, 'mini_login_image', return_value=b'\x89PNG\r\n\x1a\nfixture'):
            ticket = self.post(browser, 'patient_wechat_qr_start', {}).json()['data']['ticket']
        with patch.object(auth_providers, 'wechat_subject', return_value=('WECHAT_MINI', app_id, subject)):
            approved = self.post(native, 'mini_web_login', {
                'ticket': ticket, 'code': 'isolated-new-wechat-code', 'decision': 'approve', 'confirmed': 'on',
            }, HTTP_X_ADC_ACCOUNT=login.json()['data']['account_token'])
        self.assertEqual(approved.status_code, 200)
        done = self.post(browser, 'patient_wechat_qr_complete', {'ticket': ticket})
        self.assertEqual(done.status_code, 200)
        self.assertEqual(browser.session[AUTH_USER_KEY], str(self.target.pk))
        self.assertEqual(browser.session[EPOCH_KEY], self.target.session_epoch)
        clients = {'patient': browser, 'native': native}
        contexts = {key: self.context(client) for key, client in clients.items()}
        self.govern('force_logout')
        self.assert_all_channels_revoked(clients, contexts, before=self.target.session_epoch)

    def test_missing_epoch_is_rejected_before_public_handlers_or_workspace_lookup(self):
        for channel, name in (
            ('login', 'assistant_api'),
            ('mini_login', 'mini_public_discovery'),
            ('mini_login', 'mini_session'),
        ):
            with self.subTest(route=name):
                client = self.sign_in(channel)
                legacy_session = client.session
                legacy_session.pop(EPOCH_KEY)
                legacy_session.save()
                before = WorkspaceContext.objects.count()
                args = ['staff'] if name == 'assistant_api' else []
                response = client.get(reverse(name, args=args))
                if name == 'mini_session':
                    self.assertEqual(response.status_code, 200)
                    self.assertFalse(response.json()['data']['authenticated'])
                    self.assertFalse(response.json()['data']['account_authenticated'])
                    self.assertNotIn('workspace_token', response.json()['data'])
                else:
                    self.assertEqual(response.status_code, 401)
                    self.assertEqual(response['Content-Type'], 'application/json')
                self.assertNotIn(AUTH_USER_KEY, client.session)
                self.assertEqual(WorkspaceContext.objects.count(), before)

    def test_epoch_database_constraint_and_django_login_signal(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            UserAccount.objects.filter(pk=self.target.pk).update(session_epoch=0)
        client = Client()
        client.force_login(self.target)
        self.assertEqual(client.session[EPOCH_KEY], self.target.session_epoch)
        original = governance.target_token(self.tech, self.target)
        self.govern('force_logout', token=original)
        self.assertNotIn(AUTH_USER_KEY, client.get(reverse('mini_session')).wsgi_request.session)
        with self.assertRaises(RuleError):
            self.govern('force_logout', token=original)

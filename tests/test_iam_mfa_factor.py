"""Real PostgreSQL challenge, enrollment, and recovery-code coverage."""

import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import re
from threading import Barrier
from unittest.mock import patch

from django.db import IntegrityError, close_old_connections, transaction
from django.test import Client, SimpleTestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts import mfa, mfa_crypto as crypto
from accounts.models import MfaRecoveryCode, TotpCredential, UserAccount
from care.models import AuditEvent
from tests.test_v07 import V07Fixture
from workspaces.context import SESSION_KEY, token_for


class MfaAlgorithmTests(SimpleTestCase):
    def test_rfc6238_sha1_appendix_b(self):
        secret = b'12345678901234567890'
        for second, expected in [(59, '94287082'), (1111111109, '07081804'), (1111111111, '14050471'),
                                 (1234567890, '89005924'), (2000000000, '69279037'), (20000000000, '65353130')]:
            with self.subTest(second=second):
                self.assertEqual(crypto.totp_code(secret, second // 30, digits=8), expected)

    def test_authenticated_envelope_binds_account_and_supports_key_rotation(self):
        secret = b'12345678901234567890'
        original_key = 'test-original-key' * 4
        with override_settings(SECRET_KEY=original_key, SECRET_KEY_FALLBACKS=[]):
            envelope = crypto.encrypt_secret(secret, 31)
            self.assertNotEqual(envelope, crypto.encrypt_secret(secret, 31))
            self.assertNotIn(crypto.manual_secret(secret), envelope)
            self.assertEqual(crypto.decrypt_secret(envelope, 31), secret)
            with self.assertRaises(ValueError):
                crypto.decrypt_secret(envelope, 32)
            changed = bytearray(base64.urlsafe_b64decode(envelope[3:]))
            changed[crypto.NONCE_BYTES] ^= 1
            with self.assertRaises(ValueError):
                crypto.decrypt_secret('v1.' + base64.urlsafe_b64encode(changed).decode(), 31)
        with override_settings(SECRET_KEY='test-current-key' * 4, SECRET_KEY_FALLBACKS=[original_key]):
            self.assertEqual(crypto.decrypt_secret(envelope, 31), secret)


@override_settings(ADC_REQUIRE_HIGH_PRIVILEGE_MFA=False, ADC_READ_ONLY=False)
class MfaFactorTests(V07Fixture, TransactionTestCase):
    password = 'isolated-account-security-password'
    secret = b'12345678901234567890'

    def setUp(self):
        self.setup07()
        for user in (self.manager, self.front, self.tech):
            user.set_password(self.password)
            user.save(update_fields=['password'])

    @staticmethod
    def browser():
        client = Client(enforce_csrf_checks=True)
        client.get(reverse('login'))
        return client

    def request_post(self, client, route, data, *args):
        return client.post(reverse(route, args=args), data, HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)

    def password_login(self, client, user):
        return self.request_post(client, 'login', {'username': user.username, 'password': self.password})

    def verify(self, client, code):
        return self.request_post(client, 'mfa_verify', {'password': self.password, 'code': code})

    @staticmethod
    def shown_codes(response):
        return re.findall(r'<code>([A-Z2-7]{4}(?:-[A-Z2-7]{4}){3})</code>', response.content.decode())

    def enrolled(self, user):
        credential = TotpCredential.objects.create(user=user, encrypted_secret=crypto.encrypt_secret(self.secret, user.pk),
                                                   is_active=True)
        codes = [crypto.make_recovery_code() for _ in range(8)]
        MfaRecoveryCode.objects.bulk_create([
            MfaRecoveryCode(credential=credential, salted_hash=crypto.recovery_hash(code)) for code in codes
        ])
        return credential, codes

    def test_session_epoch_database_floor(self):
        self.assertEqual(self.manager.session_epoch, 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            UserAccount.objects.filter(pk=self.manager.pk).update(session_epoch=0)

    def test_public_trial_login_cannot_bind_a_private_factor_to_shared_credentials(self):
        self.manager.username = 'trial_manager'
        self.manager.save(update_fields=['username'])
        client = self.browser()
        self.assertEqual(self.password_login(client, self.manager).status_code, 302)
        with patch('portal.course_roles.public_trial_database', return_value=True):
            denied = self.request_post(client, 'mfa_enroll', {'phase': 'start', 'password': self.password})
        self.assertEqual(denied.status_code, 403)
        self.assertFalse(TotpCredential.objects.filter(user=self.manager).exists())

    @override_settings(ADC_REQUIRE_HIGH_PRIVILEGE_MFA=True)
    def test_high_role_enrollment_blocks_access_and_only_displays_new_codes_once(self):
        client = self.browser()
        self.assertRedirects(self.password_login(client, self.manager), reverse('mfa_enroll'), fetch_redirect_response=False)
        self.assertNotIn(SESSION_KEY, client.session)
        self.assertRedirects(client.get(reverse('manager_home')), reverse('mfa_enroll'), fetch_redirect_response=False)
        self.assertEqual(client.post(reverse('mfa_enroll'), {'phase': 'start', 'password': self.password}).status_code, 403)
        self.assertFalse(TotpCredential.objects.filter(user=self.manager).exists())
        ready = self.request_post(client, 'mfa_enroll', {'phase': 'start', 'password': self.password})
        self.assertEqual(ready.status_code, 200)
        self.assertIn('no-store', ready['Cache-Control'])
        manual = re.search(r'<code>([A-Z2-7]{32})</code>', ready.content.decode())[1]
        self.assertNotIn(manual, repr(dict(client.session)))
        self.assertFalse(TotpCredential.objects.get(user=self.manager).is_active)
        old_session = client.session.session_key
        now = timezone.now()
        step = int(now.timestamp()) // 30
        with patch('accounts.mfa.timezone.now', return_value=now):
            code = crypto.totp_code(base64.b32decode(manual), step)
            bound = self.request_post(client, 'mfa_enroll', {'phase': 'confirm', 'password': self.password, 'code': code})
        self.assertEqual(bound.status_code, 200)
        self.assertIn('no-store', bound['Cache-Control'])
        issued = self.shown_codes(bound)
        self.assertEqual(len(set(issued)), 8)
        self.assertNotIn(code, repr(dict(client.session)))
        self.assertNotEqual(client.session.session_key, old_session)
        self.assertEqual(self.ctx(client).role, 'MANAGER')
        self.assertContains(client.get(reverse('manager_home')), self.a.name)
        self.assertEqual(self.shown_codes(client.get(reverse('mfa_recovery'))), [])
        row = TotpCredential.objects.get(user=self.manager)
        self.assertTrue(row.is_active)
        self.assertGreaterEqual(row.last_used_step, step)
        self.assertNotIn(manual, row.encrypted_secret)
        hashes = list(row.recovery_codes.values_list('salted_hash', flat=True))
        self.assertEqual(len({digest.split('$')[0] for digest in hashes}), 8)
        self.assertTrue(all(code not in repr(hashes) for code in issued))
        audits = AuditEvent.objects.filter(event_type__in=('MFA_ENROLLMENT_STARTED', 'MFA_ENROLLED'))
        self.assertEqual(audits.count(), 2)
        self.assertNotIn(manual, repr(list(audits.values())))
        front = self.browser()
        self.assertRedirects(self.password_login(front, self.front), reverse('frontdesk_home'), fetch_redirect_response=False)

    def test_voluntary_mfa_limits_failures_and_recovery_codes_cannot_be_reused(self):
        credential, codes = self.enrolled(self.front)
        first, second = self.browser(), self.browser()
        for client in (first, second):
            self.assertRedirects(self.password_login(client, self.front), reverse('mfa_verify'), fetch_redirect_response=False)
        for _ in range(mfa.MFA_LIMIT):
            self.assertEqual(self.verify(first, 'bad-example').status_code, 400)
        wait = self.verify(second, codes[0])
        self.assertEqual(wait.status_code, 429)
        self.assertIn(int(wait.headers['Retry-After']), range(1, mfa.MFA_WINDOW_SECONDS + 1))
        TotpCredential.objects.filter(pk=credential.pk).update(failure_window_started_at=
            timezone.now() - timedelta(seconds=mfa.MFA_WINDOW_SECONDS + 1))
        self.assertEqual(self.verify(second, codes[0]).status_code, 302)
        self.assertEqual(self.verify(first, codes[0]).status_code, 400)
        self.assertEqual(self.verify(first, codes[1]).status_code, 302)
        self.assertEqual(credential.recovery_codes.filter(used_at__isnull=False).count(), 2)
        self.assertEqual(credential.recovery_codes.filter(used_at__isnull=True).count(), 6)

    def test_adjacent_totp_steps_work_and_outside_window_does_not(self):
        credential, _ = self.enrolled(self.front)
        now = timezone.now()
        step = int(now.timestamp()) // 30
        with patch('accounts.mfa.timezone.now', return_value=now):
            for drift, expected in [(-2, 400), (-1, 302), (-1, 400), (1, 302), (2, 400)]:
                with self.subTest(drift=drift, expected=expected):
                    client = self.browser()
                    self.password_login(client, self.front)
                    self.assertEqual(self.verify(client, crypto.totp_code(self.secret, step + drift)).status_code, expected)
        credential.refresh_from_db()
        self.assertEqual(credential.last_used_step, step + 1)

    def test_concurrent_totp_cannot_pass_in_two_browser_sessions(self):
        self.enrolled(self.front)
        clients = [self.browser(), self.browser()]
        for client in clients:
            self.password_login(client, self.front)
        ready = Barrier(2, timeout=10)
        now = timezone.now()
        code = crypto.totp_code(self.secret, int(now.timestamp()) // 30)

        def submit(client):
            close_old_connections()
            try:
                ready.wait()
                return self.verify(client, code).status_code
            finally:
                close_old_connections()

        with patch('accounts.mfa.timezone.now', return_value=now), ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(submit, clients)), [302, 400])

    def test_native_session_and_verify_share_the_same_patient_only_mfa_boundary(self):
        self.pa.set_password(self.password)
        self.pa.save(update_fields=['password'])
        self.enrolled(self.pa)
        first, second = self.browser(), self.browser()
        for client in (first, second):
            primary = self.request_post(client, 'mini_login', {'username': self.pa.username, 'password': self.password})
            self.assertEqual(primary.status_code, 200)
            for data in (primary.json()['data'], client.get(reverse('mini_session')).json()['data']):
                self.assertFalse(data['authenticated'])
                self.assertFalse(data['account_authenticated'])
                self.assertEqual(data['mfa_phase'], 'verify')
                self.assertTrue({'workspace_id', 'workspace_token', 'patient_name', 'account_id'}.isdisjoint(data))
            self.assertNotIn(SESSION_KEY, client.session)
            protected = client.get(reverse('mini_overview'))
            self.assertEqual((protected.status_code, protected.json()['code']), (401, 'MFA_REQUIRED'))
        old_session = first.session.session_key
        old_csrf = first.cookies['csrftoken'].value
        now = timezone.now()
        fields = {'password': self.password, 'code': crypto.totp_code(self.secret, int(now.timestamp()) // 30)}
        with patch('accounts.mfa.timezone.now', return_value=now):
            self.assertEqual(first.post(reverse('mini_mfa_verify'), fields).status_code, 403)
            passed = self.request_post(first, 'mini_mfa_verify', fields)
            self.assertEqual(passed.status_code, 200)
            self.assertTrue(passed.json()['data']['authenticated'])
            replay = self.request_post(second, 'mini_mfa_verify', fields)
            self.assertEqual((replay.status_code, replay.json()['code']), (400, 'MFA_INVALID'))
        self.assertNotEqual(first.session.session_key, old_session)
        self.assertNotEqual(first.cookies['csrftoken'].value, old_csrf)
        self.assertEqual(self.ctx(first).role, 'PATIENT')
        self.assertNotIn(SESSION_KEY, second.session)

    def test_reset_clears_factors_and_revokes_sessions_and_protects_technical_authority(self):
        credential, codes = self.enrolled(self.manager)
        current = self.browser()
        admin = self.browser()
        self.password_login(current, self.manager)
        self.assertEqual(self.verify(current, codes[0]).status_code, 302)
        self.password_login(admin, self.tech)
        preview = admin.get(reverse('mfa_admin_reset', args=[self.manager.pk]))
        self.assertEqual(preview.status_code, 200)
        token = preview.context['form'].initial['target_token']
        fields = {'target_token': token, 'password': self.password, 'confirmed': 'on',
                  'workspace_token': token_for(self.ctx(admin))}
        self.assertEqual(admin.post(reverse('mfa_admin_reset', args=[self.manager.pk]), fields).status_code, 403)
        self.assertEqual(self.request_post(admin, 'mfa_admin_reset', fields, self.manager.pk).status_code, 302)
        self.assertEqual(self.request_post(admin, 'mfa_admin_reset', fields, self.manager.pk).status_code, 409)
        self.assertEqual(admin.get(reverse('mfa_admin_reset', args=[self.tech.pk])).status_code, 403)
        self.assertEqual(current.get(reverse('manager_home')).status_code, 302)
        self.assertNotIn('adc_session_epoch', current.session)
        credential.refresh_from_db()
        self.manager.refresh_from_db()
        self.assertEqual(self.manager.session_epoch, 2)
        self.assertTrue(self.manager.check_password(self.password))
        self.assertEqual((credential.is_active, credential.encrypted_secret, credential.last_used_step), (False, '', None))
        self.assertFalse(credential.recovery_codes.exists())
        self.assertEqual(AuditEvent.objects.filter(event_type='MFA_ADMIN_RESET').count(), 1)

    def test_regeneration_invalidates_every_prior_code_and_read_only_blocks_factor_writes(self):
        credential, codes = self.enrolled(self.front)
        client = self.browser()
        self.password_login(client, self.front)
        self.assertEqual(self.verify(client, codes[0]).status_code, 302)
        values = {'password': self.password, 'code': codes[1]}
        with override_settings(ADC_READ_ONLY=True):
            self.assertEqual(self.request_post(client, 'mfa_recovery', values).status_code, 403)
        self.assertEqual(credential.recovery_codes.filter(used_at__isnull=True).count(), 7)
        rotated = self.request_post(client, 'mfa_recovery', values)
        self.assertEqual(rotated.status_code, 200)
        issued = self.shown_codes(rotated)
        self.assertEqual(len(set(issued)), 8)
        self.assertNotIn(codes[1], rotated.content.decode())
        self.assertEqual(credential.recovery_codes.filter(used_at__isnull=True).count(), 8)
        again = self.browser()
        self.password_login(again, self.front)
        self.assertEqual(self.verify(again, codes[2]).status_code, 400)
        self.assertEqual(self.verify(again, issued[0]).status_code, 302)

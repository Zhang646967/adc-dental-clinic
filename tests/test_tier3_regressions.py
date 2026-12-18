"""Django SimpleTestCase regressions for Tier 3 clinical safety, security, and UX fixes."""
from datetime import timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.test import SimpleTestCase, override_settings
from django.utils import timezone

from accounts.password_limits import client_ip
from adc_core.security import PrivateResponseMiddleware
from clinical.archive_display import sections
from clinical.consent_forms import ConsentActionForm
from clinical.encounter_forms import ClinicalNotesForm
from portal import course_roles


class Tier3SecurityAndUxRegressionTests(SimpleTestCase):
    def test_version_and_permissions_policy_header(self):
        self.assertEqual(settings.ADC_VERSION, '1.2.0')
        middleware = PrivateResponseMiddleware(lambda req: HttpResponse('ok'))
        response = middleware(SimpleNamespace(user=SimpleNamespace(is_authenticated=False)))
        self.assertEqual(
            response['Permissions-Policy'],
            'geolocation=(self), camera=(), microphone=(), payment=(), usb=()',
        )

    @override_settings(SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https'))
    def test_client_ip_enforces_private_proxy_boundary(self):
        public_peer = SimpleNamespace(META={'REMOTE_ADDR': '11.0.0.41', 'HTTP_X_ADC_CLIENT_IP': '203.0.113.9'})
        self.assertEqual(client_ip(public_peer, strict=True), '11.0.0.41')
        private_proxy = SimpleNamespace(META={'REMOTE_ADDR': '10.24.0.1', 'HTTP_X_ADC_CLIENT_IP': '11.0.0.41'})
        self.assertEqual(client_ip(private_proxy, strict=True), '11.0.0.41')
        mapped_proxy = SimpleNamespace(META={'REMOTE_ADDR': '::ffff:10.24.0.1', 'HTTP_X_ADC_CLIENT_IP': '::ffff:11.0.0.41'})
        self.assertEqual(client_ip(mapped_proxy, strict=True), '11.0.0.41')
        with self.assertRaises(ValueError):
            client_ip(SimpleNamespace(META={'REMOTE_ADDR': 'not-an-ip'}), strict=True)

    @override_settings(ADC_CLINICAL_SYNTHETIC=True, ADC_CLINIC_INSTALLATION='')
    def test_public_trial_roles_rejects_technical_account(self):
        with TemporaryDirectory() as directory:
            roster = Path(directory) / 'public.json'
            roster.write_text(json.dumps({
                'purpose': 'public-role-trial-v1',
                'database': 'adc_public_trial_security_check',
                'expires_at': (timezone.now() + timedelta(hours=1)).isoformat(),
                'roles': {
                    'front': {'username': 'trial_front', 'password': 'pw'},
                    'technical': {'username': 'trial_technical', 'password': 'pw'},
                },
            }), encoding='utf-8')
            fake_conn = SimpleNamespace(settings_dict={'NAME': 'adc_public_trial_security_check'})
            with override_settings(ADC_PUBLIC_TRIAL_ROLE_FILE=str(roster)), \
                 patch('portal.course_roles.connection', fake_conn):
                roles = course_roles.public_trial_roles()
                self.assertIn('front', roles)
                self.assertNotIn('technical', roles)
                self.assertIsNone(
                    course_roles.eligible_account('technical', {'username': 'trial_technical', 'password': 'pw'})
                )

    def test_proxy_consent_form_uses_proxy_signing_labels(self):
        written = dict(ConsentActionForm(doctor=False, proxy=True, proxy_kind='WRITTEN').fields['action'].choices)
        self.assertEqual(written['QUESTION'], '代理提问')
        self.assertEqual(written['AGREED'], '代理同意（基于书面医疗授权）')
        self.assertEqual(written['DECLINED'], '代理拒绝')
        self.assertEqual(written['DEFERRED'], '代理暂缓')
        guardian = dict(ConsentActionForm(doctor=False, proxy=True, proxy_kind='GUARDIAN').fields['action'].choices)
        self.assertEqual(guardian['AGREED'], '代理同意（基于监护医疗授权）')

    def test_examination_form_provides_fdi_placeholder(self):
        placeholder = ClinicalNotesForm.base_fields['examination'].widget.attrs.get('placeholder', '')
        self.assertIn('#36', placeholder)
        self.assertIn('牙位36', placeholder)

    def test_archive_display_localizes_enums_and_masks_uuids_and_routes(self):
        snapshot = {
            'clinical_source': {
                'visit': {'id': 1, 'status': 'CHECKED_IN'},
                'care': {'state': 'DRAFT'},
                'plans': [{'plan_id': 7, 'disclosures': {
                    '785b5dd7-6768-4286-a667-6702cfaa4038': {
                        'purpose': '控制深龋进展', 'risks': '术后可能敏感', 'prepared': True,
                    },
                }}],
            },
            'issues': [{'code': 'DOCUMENT_MISSING', 'message': '完整病历文书尚未由医师确认。', 'route': 'clinical_document', 'owner': '负责医师'}],
        }
        rendered = json.dumps(sections(snapshot), ensure_ascii=False)
        for leaked in ('CHECKED_IN', 'DRAFT', 'DOCUMENT_MISSING', 'clinical_document', '785b5dd7-6768-4286-a667-6702cfaa4038', 'plan来源编号'):
            self.assertNotIn(leaked, rendered)
        for localized in ('已到诊（接诊中）', '草稿（待确认）', '缺少已确认病历文书', '治疗目的与适用范围', '主要风险与不确定性', '步骤1', '治疗方案来源编号'):
            self.assertIn(localized, rendered)

    def test_error_templates_for_404_500_and_patient_403(self):
        page_404 = render_to_string('404.html', {'request_id': 'req404'})
        self.assertIn('未找到请求的页面', page_404)
        self.assertIn('req404', page_404)
        page_500 = render_to_string('500.html', {'request_id': 'req500'})
        self.assertNotIn('href="/"', page_500)
        self.assertIn('/workspace/', page_500)
        patient_403 = render_to_string('403.html', {
            'request': SimpleNamespace(workspace=SimpleNamespace(role='PATIENT')),
            'read_only_denial': False,
            'request_id': 'req403',
        })
        self.assertIn('当前授权范围暂不支持查看此页面', patient_403)
        self.assertNotIn('工作台', patient_403)
        self.assertNotIn('这次操作没有保存', patient_403)

    def test_archive_summary_reads_actor_workspace_across_front_manager_and_hq(self):
        from accounts.models import RoleAssignment
        from clinical import archive_selectors

        cases = (
            ('FRONT_DESK', 1, False, False),
            ('FRONT_DESK', 1, True, True),
            ('MANAGER', 1, True, False),
            ('HQ', None, False, False),
        )
        for role, clinic_id, has_duty, expected in cases:
            with self.subTest(role=role, has_duty=has_duty):
                actor = SimpleNamespace(_adc_workspace=SimpleNamespace(role=role, clinic_id=clinic_id))
                with patch.object(archive_selectors, 'require_active', return_value=None), \
                     patch.object(archive_selectors, 'clinic_ids', return_value=[clinic_id] if clinic_id else []), \
                     patch.object(RoleAssignment.objects, 'filter') as mock_ra:
                    mock_ra.return_value.exists.return_value = has_duty
                    result = archive_selectors.summary(actor)
                self.assertIs(result['can_verify_record_copies'], expected)
                if role == 'FRONT_DESK':
                    self.assertTrue(mock_ra.called)
                else:
                    self.assertEqual(result['front_rows'], [])
                    self.assertFalse(mock_ra.called)

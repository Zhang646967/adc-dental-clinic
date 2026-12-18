"""Static and isolated runtime checks for Tier 3 clinical safety, UX, and security fixes."""
import ast
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]

DJANGO_PROBE = """
import json, tempfile
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import django
django.setup()

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db.models import Exists, OuterRef, Q
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.test import override_settings
from django.utils import timezone

from accounts.password_limits import client_ip
from adc_core.security import PrivateResponseMiddleware
from clinical.archive_display import sections
from clinical.consent_forms import ConsentActionForm
from clinical.encounter_forms import ClinicalNotesForm
from patients.models import Patient
from patients.selectors import active_same_names_in_clinic
from portal import course_roles
from scheduling.models import Visit
from workspaces.middleware import WorkspaceMiddleware

# 1. Version & Permissions-Policy
assert settings.ADC_VERSION == '1.2.0', settings.ADC_VERSION
mw = PrivateResponseMiddleware(lambda req: HttpResponse('ok'))
resp = mw(SimpleNamespace(user=SimpleNamespace(is_authenticated=False)))
assert resp['Permissions-Policy'] == 'geolocation=(self), camera=(), microphone=(), payment=(), usb=()', resp['Permissions-Policy']

# 2. client_ip private-proxy enforcement
with override_settings(SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https')):
    pub = SimpleNamespace(META={'REMOTE_ADDR': '11.0.0.41', 'HTTP_X_ADC_CLIENT_IP': '1.2.3.4'})
    assert client_ip(pub, strict=True) == '11.0.0.41'
    priv = SimpleNamespace(META={'REMOTE_ADDR': '10.24.0.1', 'HTTP_X_ADC_CLIENT_IP': '11.0.0.41'})
    assert client_ip(priv, strict=True) == '11.0.0.41'
    mapped = SimpleNamespace(META={'REMOTE_ADDR': '::ffff:10.24.0.1', 'HTTP_X_ADC_CLIENT_IP': '::ffff:11.0.0.41'})
    assert client_ip(mapped, strict=True) == '11.0.0.41'

# 3. public_trial_roles rejects technical / SYSADMIN
with tempfile.TemporaryDirectory() as tmp:
    roster_path = Path(tmp) / 'public.json'
    roster_path.write_text(json.dumps({
        'purpose': 'public-role-trial-v1',
        'database': 'adc_public_trial_tier3',
        'expires_at': (timezone.now() + timedelta(hours=1)).isoformat(),
        'roles': {
            'front': {'username': 'trial_front', 'password': 'pw'},
            'technical': {'username': 'trial_technical', 'password': 'pw'},
        },
    }), encoding='utf-8')
    fake_conn = SimpleNamespace(settings_dict={'NAME': 'adc_public_trial_tier3'})
    with override_settings(ADC_CLINICAL_SYNTHETIC=True, ADC_CLINIC_INSTALLATION='',
                           ADC_PUBLIC_TRIAL_ROLE_FILE=str(roster_path)), \
         patch('portal.course_roles.connection', fake_conn):
        roles = course_roles.public_trial_roles()
        assert 'front' in roles and 'technical' not in roles, roles
        assert course_roles.eligible_account('technical', {'username': 'trial_technical', 'password': 'pw'}) is None

# 4. ConsentActionForm proxy labels
proxy_form = ConsentActionForm(doctor=False, proxy=True, proxy_kind='WRITTEN')
proxy_choices = dict(proxy_form.fields['action'].choices)
assert proxy_choices['QUESTION'] == '代理提问', proxy_choices
assert proxy_choices['AGREED'] == '代理同意（基于书面医疗授权）', proxy_choices
assert proxy_choices['DECLINED'] == '代理拒绝', proxy_choices
assert proxy_choices['DEFERRED'] == '代理暂缓', proxy_choices
guardian_form = ConsentActionForm(doctor=False, proxy=True, proxy_kind='GUARDIAN')
assert dict(guardian_form.fields['action'].choices)['AGREED'] == '代理同意（基于监护医疗授权）'

# 5. ClinicalNotesForm placeholder
assert '#36' in ClinicalNotesForm.base_fields['examination'].widget.attrs.get('placeholder', '')

# 6. Archive snapshot display localization & UUID/route masking
sample_snapshot = {
    'clinical_source': {
        'visit': {'id': 1, 'status': 'CHECKED_IN'},
        'care': {'state': 'DRAFT'},
        'plans': [{'plan_id': 1, 'disclosures': {
            '785b5dd7-6768-4286-a667-6702cfaa4038': {'purpose': '修复龋坏', 'risks': '术后敏感', 'prepared': True}
        }}],
    },
    'issues': [{'code': 'DOCUMENT_MISSING', 'message': '缺少病历文书', 'route': 'clinical_document', 'owner': '负责医师'}],
}
rendered_sections = sections(sample_snapshot)
flat_text = json.dumps(rendered_sections, ensure_ascii=False)
for forbidden in ('CHECKED_IN', 'DRAFT', 'DOCUMENT_MISSING', 'clinical_document', '785b5dd7-6768-4286-a667-6702cfaa4038', 'plan来源编号'):
    assert forbidden not in flat_text, f'Leaked {forbidden} in {flat_text}'
for expected in ('已到诊（接诊中）', '草稿（待确认）', '缺少已确认病历文书', '治疗目的与适用范围', '主要风险与不确定性', '步骤1', '治疗方案来源编号'):
    assert expected in flat_text, f'Missing {expected} in {flat_text}'

# 7. SQL compilation of new Exists same_name + Right patient_no_tail annotations (no DB connection required)
from django.db.models.functions import Right
from scheduling.worklists import with_record_start
base_handoffs = (
    with_record_start(Visit.objects.filter(status='CHECKED_IN'))
    .select_related('clinic', 'dentist', 'patient')
    .only('visit_no', 'attended_at', 'scheduled_start', 'scheduled_end', 'status',
          'clinic__name', 'dentist__name', 'patient__name')
)
front_qs = base_handoffs.annotate(
    same_name=Exists(active_same_names_in_clinic(1, name=OuterRef('patient__name'), patient_id=OuterRef('patient_id'))),
    patient_no_tail=Right('patient__patient_no', 8),
)
dentist_qs = base_handoffs.annotate(
    same_name=Exists(Patient.objects.filter(
        Q(created_in_clinic_id=OuterRef('clinic_id')) | Q(visits__clinic_id=OuterRef('clinic_id')),
        name=OuterRef('patient__name'), is_active=True,
    ).exclude(pk=OuterRef('patient_id'))),
    patient_no_tail=Right('patient__patient_no', 8),
)
for qs in (front_qs, dentist_qs):
    sql = str(qs.query)
    assert 'EXISTS' in sql and 'adc_patient' in sql and 'patient_no_tail' in sql, sql
    for private_col in ('"clinical_note"', '"allergy_review_snapshot"', '"chief_complaint"', '"total_amount"'):
        assert private_col not in sql, sql

# 8. Error templates render without DB
html_404 = render_to_string('404.html', {'request_id': 'req123'})
assert '未找到请求的页面' in html_404 and 'req123' in html_404
html_500 = render_to_string('500.html', {'request_id': 'req500'})
assert 'href="/"' not in html_500 and '/workspace/' in html_500
html_403_patient = render_to_string('403.html', {
    'request': SimpleNamespace(workspace=SimpleNamespace(role='PATIENT')),
    'read_only_denial': False, 'request_id': 'req403',
})
assert '当前授权范围暂不支持查看此页面' in html_403_patient
assert '工作台' not in html_403_patient and '这次操作没有保存' not in html_403_patient

# 9. Patient 403 middleware routing
wm = WorkspaceMiddleware(lambda r: None)
req_patient = SimpleNamespace(
    path='/portal/billing/',
    workspace=SimpleNamespace(role='PATIENT'),
    META={},
)
with patch('workspaces.middleware.render', side_effect=lambda req, tpl, ctx, status=200: (tpl, ctx, status)):
    tpl, ctx, status = wm.error(req_patient, '当前就诊权限不包含此项业务', 403)
    assert (tpl, status) == ('portal/access_restricted.html', 403), (tpl, status)

# 10. archive_selectors.summary handles FRONT_DESK / MANAGER / HQ when require_active returns None
from clinical import archive_selectors
from accounts.models import RoleAssignment
for role, clinic_id, has_copy_duty, expected_copy in (
    ('FRONT_DESK', 1, False, False),
    ('FRONT_DESK', 1, True, True),
    ('MANAGER', 1, True, False),
    ('HQ', None, False, False),
):
    fake_actor = SimpleNamespace(_adc_workspace=SimpleNamespace(role=role, clinic_id=clinic_id))
    with patch.object(archive_selectors, 'require_active', return_value=None), \
         patch.object(archive_selectors, 'clinic_ids', return_value=[clinic_id] if clinic_id else []), \
         patch.object(RoleAssignment.objects, 'filter') as mock_ra:
        mock_ra.return_value.exists.return_value = has_copy_duty
        out = archive_selectors.summary(fake_actor)
        assert out['can_verify_record_copies'] is expected_copy, (role, out['can_verify_record_copies'])
        if role == 'FRONT_DESK':
            assert mock_ra.called
        else:
            assert out['front_rows'] == [] and not mock_ra.called

print('ALL_DJANGO_PROBES_OK')
"""


class Tier3WebSecurityAndUxChecks(unittest.TestCase):
    def test_django_runtime_probes_pass(self):
        env = dict(
            os.environ,
            DJANGO_SETTINGS_MODULE='config.settings.test',
            DJANGO_SECRET_KEY='isolated-tier3-check-secret-key-at-least-fifty-characters-long',
            POSTGRES_PASSWORD='isolated-check-placeholder',
            DB_HOST='127.0.0.1',
            DB_PORT='1',
        )
        proc = subprocess.run(
            [sys.executable, '-c', DJANGO_PROBE],
            cwd=ROOT, env=env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn('ALL_DJANGO_PROBES_OK', proc.stdout)

    def test_prescription_detail_keeps_bound_allergy_and_prints_allergy_safety_block(self):
        template = (ROOT / 'templates/clinical/prescription_detail.html').read_text(encoding='utf-8')
        self.assertIn('medical-print-only medical-print-safety', template)
        self.assertIn('患者已知过敏原', template)
        self.assertIn('同名患者警示', template)
        allergy_index = template.index('本版本绑定的医师复核过敏资料')
        before = template[:allergy_index]
        self.assertNotIn('{% if editable %}', before)
        views = (ROOT / 'clinical/prescription_views.py').read_text(encoding='utf-8')
        self.assertIn('confirmed_allergy=cmd.submitted_allergy_snapshot(version),', views)
        self.assertIn('patient_allergy_names=patient_allergy_names', views)
        self.assertIn('patient_same_name=has_active_same_name_in_clinic', views)

    def test_chairside_examination_exposes_dental_source_and_isolated_scopes(self):
        chairside = (ROOT / 'templates/clinical/_chairside.html').read_text(encoding='utf-8')
        self.assertIn('<p class="care-notes" data-dental-source="finding">{{ payload.examination }}</p>', chairside)
        js = (ROOT / 'static/dental-chart.js').read_text(encoding='utf-8')
        self.assertIn("source.closest('[data-dental-scope]') === scope", js)

    def test_finance_worklist_includes_daily_close_and_cash_review(self):
        src = (ROOT / 'workspaces/worklists.py').read_text(encoding='utf-8')
        for token in ('DailyClose', 'CashEntry', 'AdvanceAllocation', 'daily_close_detail', 'cash_detail'):
            self.assertIn(token, src)

    def test_archive_summary_gates_record_copies_link_by_special_duty(self):
        tpl = (ROOT / 'templates/clinical/archive_summary.html').read_text(encoding='utf-8')
        self.assertIn('{% if can_verify_record_copies %}', tpl)
        self.assertNotIn("{% if request.workspace.role == 'FRONT_DESK' %}", tpl)
        sel = (ROOT / 'clinical/archive_selectors.py').read_text(encoding='utf-8')
        self.assertIn('can_verify_record_copies=True', sel)

    def test_nginx_examples_set_client_ip_and_hide_server_tokens(self):
        example = (ROOT / 'deployment/nginx.conf.example').read_text(encoding='utf-8')
        self.assertEqual(example.count('proxy_set_header X-ADC-Client-IP $remote_addr;'), 2)
        course = (ROOT / 'deployment/nginx.course.conf').read_text(encoding='utf-8')
        self.assertIn('server_tokens off;', course)

    def test_mfa_and_external_identity_hardening_and_clean_locks(self):
        mfa_views = (ROOT / 'accounts/mfa_views.py').read_text(encoding='utf-8')
        self.assertGreaterEqual(mfa_views.count('request.session.cycle_key()'), 2)
        mini_api = (ROOT / 'portal/mini_api.py').read_text(encoding='utf-8')
        self.assertIn('request.session.cycle_key()', mini_api)
        ext = (ROOT / 'accounts/external_identity.py').read_text(encoding='utf-8')
        self.assertGreaterEqual(ext.count('require_personal_password(user)'), 4)
        pauth = (ROOT / 'accounts/patient_auth.py').read_text(encoding='utf-8')
        self.assertGreaterEqual(pauth.count('require_personal_password('), 3)
        self.assertIn('from accounts.password_limits import client_ip', pauth)
        mini_med = (ROOT / 'portal/mini_medical.py').read_text(encoding='utf-8')
        self.assertIn('get_object_or_404(_visible_cases(request.user),pk=pk)', mini_med)
        self.assertNotIn('get_object_or_404(MedicalProxy,pk=pk)', mini_med)
        archives = (ROOT / 'clinical/archives.py').read_text(encoding='utf-8')
        self.assertIn("ClinicalDocument.objects.select_for_update().filter(encounter=encounter).order_by('pk')", archives)
        gov = (ROOT / 'accounts/governance.py').read_text(encoding='utf-8')
        self.assertIn('require_personal_password(target)', gov)

    def test_preflight_has_no_duplicate_import_and_pyproject_drops_f811_ignore(self):
        tree = ast.parse((ROOT / 'clinical/preflight.py').read_text(encoding='utf-8'))
        consent_event_imports = [
            alias.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
            for alias in node.names if alias.name == 'ConsentEvent'
        ]
        self.assertEqual(consent_event_imports, ['ConsentEvent'])
        pyproject = (ROOT / 'pyproject.toml').read_text(encoding='utf-8')
        self.assertNotIn('F811', pyproject)

    def test_ux_templates_layout_and_start_here_banner(self):
        css = (ROOT / 'static/patient_layout.css').read_text(encoding='utf-8')
        self.assertIn('repeat(auto-fit, minmax(min(100%, 13rem), 1fr))', css)
        portal_base = (ROOT / 'templates/portal/base.html').read_text(encoding='utf-8')
        for route_name in ('portal_plans', 'portal_report_notices', 'portal_funds', 'portal_invoice'):
            self.assertIn(route_name, portal_base)
        nursing = (ROOT / 'templates/supplies/nursing_queue.html').read_text(encoding='utf-8')
        self.assertIn('status-badge status-danger', nursing)
        self.assertIn('slice:"-8:"', nursing)
        worklist_tpl = (ROOT / 'templates/workspaces/business_worklist.html').read_text(encoding='utf-8')
        self.assertIn('item.same_name', worklist_tpl)
        self.assertIn('item.patient_no_tail', worklist_tpl)
        start_here = (ROOT / 'START_HERE.html').read_text(encoding='utf-8')
        self.assertIn('https://lijiahao.duckdns.org/experience/', start_here)
        self.assertIn('2027-01-31', start_here)
        self.assertNotRegex(start_here, r'<a[^>]+lijiahao\.duckdns\.org')


if __name__ == '__main__':
    unittest.main()

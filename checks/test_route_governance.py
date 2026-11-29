"""Every resolved URL has one explicit workspace policy."""
import ast
import json
import os
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REGISTRIES = {'PUBLIC', 'ROLE_FREE', 'ROUTES'}
MINI_PUBLIC = {
    'mini_session', 'mini_login', 'mini_logout', 'mini_course_role',
    'mini_wechat_login', 'mini_sms_send', 'mini_sms_confirm', 'mini_sms_captcha',
    'mini_account_local_login',
    'mini_public_discovery', 'mini_public_index', 'mini_public_services', 'mini_public_service',
    'mini_public_clinic', 'mini_public_dentists', 'mini_public_dentist',
}
MINI_ROLE_FREE = {
    'mini_mfa_verify', 'mini_account_profile', 'mini_account_phone',
    'mini_account_unlink', 'mini_account_password', 'mini_account_activate',
    'mini_enrollment_preview', 'mini_enrollment_confirm', 'mini_enrollment_withdraw',
    'mini_wechat_bind', 'mini_wechat_phone', 'mini_sms_bind_send', 'mini_sms_bind_confirm',
    'mini_web_login', 'mini_medical_authorizations', 'mini_medical_authorization',
    'mini_record_copies', 'mini_record_copy_options', 'mini_record_copy_submit',
    'mini_record_copy_confirm', 'mini_record_copy_download', 'mini_record_copy',
    'mini_record_copy_action',
}


def _reflect():
    import django

    django.setup()
    from django.urls import get_resolver, URLPattern, URLResolver
    from workspaces.middleware import PUBLIC, ROLE_FREE, ROUTES, route_roles

    def patterns(resolver, prefix=''):
        for entry in resolver.url_patterns:
            route = prefix + str(entry.pattern)
            if isinstance(entry, URLResolver):
                yield from patterns(entry, route)
            elif isinstance(entry, URLPattern):
                yield entry.name, route
            else:
                raise TypeError('Unsupported Django URL entry')

    return {
        'urls': list(patterns(get_resolver())),
        'PUBLIC': sorted(PUBLIC),
        'ROLE_FREE': sorted(ROLE_FREE),
        'ROUTES': {name: sorted(roles) for name, roles in ROUTES.items()},
        'assistant_roles': {audience: sorted(route_roles('assistant_api', {'audience': audience}))
                            for audience in ('patient', 'staff', 'unknown')},
        'unregistered_roles': {name: sorted(route_roles(name, {}))
                               for name in ('mini_unregistered', 'portal_unregistered')},
    }


def _declared_names():
    tree = ast.parse((ROOT / 'workspaces/middleware.py').read_text(encoding='utf-8'))
    initial = {node.targets[0].id: node.value for node in tree.body
               if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)}

    def keys(value):
        if isinstance(value, ast.Name):
            return keys(initial[value.id])
        entries = value.keys if isinstance(value, ast.Dict) else value.elts
        return [ast.literal_eval(entry) for entry in entries]

    declarations = {name: keys(initial[name]) for name in REGISTRIES}
    for statement in tree.body:
        if not isinstance(statement, ast.Expr) or not isinstance(statement.value, ast.Call):
            continue
        call = statement.value
        fn = call.func
        if isinstance(fn, ast.Attribute) and fn.attr == 'update' and isinstance(fn.value, ast.Name):
            if fn.value.id in REGISTRIES:
                for arg in call.args:
                    declarations[fn.value.id].extend(keys(arg))
    return declarations


class RouteGovernanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Reflection only loads Django's URL configuration. This process has
        # isolated settings, does no database work and needs no local .env.
        env = dict(os.environ, DJANGO_SETTINGS_MODULE='config.settings.test',
                   DJANGO_SECRET_KEY='isolated-synthetic-key-for-route-configuration-reflection-only',
                   POSTGRES_PASSWORD='isolated-reflection-placeholder',
                   DB_HOST='127.0.0.1', DB_PORT='1')
        completed = subprocess.run(
            [sys.executable, '-c', 'import json; from checks.test_route_governance import _reflect; print(json.dumps(_reflect()))'],
            cwd=ROOT, env=env, check=True, capture_output=True, text=True, timeout=30,
        )
        cls.reflection = json.loads(completed.stdout)

    def test_all_resolved_url_patterns_are_named_and_registered_exactly_once(self):
        urls = self.reflection['urls']
        self.assertTrue(urls)
        self.assertFalse([route for name, route in urls if not name or not name.strip()])
        names = Counter(name for name, route in urls)
        self.assertEqual({name: total for name, total in names.items() if total != 1}, {})
        classifications = Counter(name for group in REGISTRIES for name in self.reflection[group])
        self.assertEqual({name: total for name, total in classifications.items() if total != 1}, {})
        self.assertEqual(names.keys() - classifications.keys(), set(), 'Missing workspace declarations')
        self.assertEqual(classifications.keys() - names.keys(), set(), 'Stale workspace declarations')

    def test_raw_declarations_cannot_shadow_earlier_role_entries(self):
        for group, names in _declared_names().items():
            with self.subTest(group=group):
                self.assertEqual({name: total for name, total in Counter(names).items() if total != 1}, {})
                self.assertSetEqual(set(names), set(self.reflection[group]))

    def test_mini_public_and_protected_policies_are_explicit(self):
        mini_names = {name for name, route in self.reflection['urls'] if route.startswith('api/mini/v1/')}
        self.assertTrue(mini_names)
        self.assertSetEqual(mini_names & set(self.reflection['PUBLIC']), MINI_PUBLIC)
        self.assertSetEqual(mini_names & set(self.reflection['ROLE_FREE']), MINI_ROLE_FREE)
        required_patients = mini_names - MINI_PUBLIC - MINI_ROLE_FREE
        self.assertTrue(required_patients)
        for name in required_patients:
            with self.subTest(name=name):
                self.assertEqual(self.reflection['ROUTES'][name], ['PATIENT'])
        self.assertEqual(self.reflection['unregistered_roles'], {'mini_unregistered': [], 'portal_unregistered': []})

    def test_assistant_role_gate_is_scoped_to_the_named_audience(self):
        self.assertEqual(self.reflection['assistant_roles'], {
            'patient': ['PATIENT'],
            'staff': ['DENTIST', 'FINANCE', 'FRONT_DESK', 'HQ', 'MANAGER', 'NURSE', 'PHARMACIST'],
            'unknown': [],
        })

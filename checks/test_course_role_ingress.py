"""Keep the G4 login budget scoped to exact authentication endpoints."""
import re
import unittest
from pathlib import Path


class CourseRoleIngressTests(unittest.TestCase):
    def test_login_location_is_anchored_and_covers_every_ticket_route(self):
        root = Path(__file__).resolve().parents[1] / 'deployment/g4'
        for name in ('nginx.template.conf', 'nginx.mac-tunnel.template.conf'):
            with self.subTest(name=name):
                self.assert_auth_location(root / name)

    def assert_auth_location(self, path):
        config = path.read_text(encoding='utf-8')
        locations = re.finditer(r'location ~ (\S+)\s*\{([^}]+)\}', config)
        [(pattern, _)] = [(match[1], match[2]) for match in locations
                          if 'limit_req zone=adc_login burst=10 nodelay;' in match[2]]
        self.assertTrue(pattern.startswith('^/'))
        self.assertTrue(pattern.endswith('/$'))
        login = re.compile(pattern)
        for url in ('/accounts/login/', '/accounts/course-role/', '/accounts/course-experience/', '/accounts/password/',
                    '/accounts/mfa/verify/', '/accounts/mfa/enroll/', '/accounts/mfa/recovery/',
                    '/api/mini/v1/auth/mfa/verify/', '/portal/login/', '/portal/local-login/', '/portal/auth/sms/',
                    '/api/mini/v1/login/', '/api/mini/v1/auth/course-role/',
                    '/api/mini/v1/auth/wechat/', '/api/mini/v1/account/local-login/'):
            with self.subTest(url=url):
                self.assertIsNotNone(login.fullmatch(url))
        for url in ('/prefix/accounts/course-role/', '/accounts/course-role', '/accounts/course-role/extra/',
                    '/prefix/accounts/course-experience/', '/accounts/course-experience/extra/',
                    '/accounts/manage/', '/portal/appointments/', '/api/mini/v1/visits/', '/static/course-role-picker.js'):
            with self.subTest(url=url):
                self.assertIsNone(login.fullmatch(url))

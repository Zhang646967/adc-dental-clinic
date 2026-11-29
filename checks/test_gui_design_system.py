"""Static contracts for the shared, offline staff and patient design."""
import re
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
LAYOUTS = ('templates/base.html', 'templates/portal/base.html', 'templates/accounts/mfa.html')


class GuiDesignSystemTests(unittest.TestCase):
    def test_tokens_are_first_in_the_staff_patient_and_mfa_layouts(self):
        for path in LAYOUTS:
            with self.subTest(path=path):
                html = (ROOT / path).read_text()
                first = re.search(r'<link\s+rel="stylesheet"[^>]*>', html)
                self.assertIsNotNone(first)
                self.assertIn("{% static 'design-tokens.css' %}", first[0])
                self.assertIn('class="skip" href="#main"', html)

    def test_layout_and_token_assets_are_local(self):
        for path in (*LAYOUTS, 'static/design-tokens.css', 'static/workbench.css'):
            with self.subTest(path=path):
                source = (ROOT / path).read_text()
                self.assertNotRegex(source, r'(?i)\b(?:src|href)\s*=\s*["\'](?:https?:)?//')
                self.assertNotRegex(source, r'(?i)\burl\(\s*["\']?(?:https?:)?//')
                self.assertNotIn('@import', source)

    def test_tokens_include_a_named_badge_for_each_semantic_state(self):
        source = (ROOT / 'static/design-tokens.css').read_text()
        for status in ('danger', 'warn', 'ok', 'info', 'muted'):
            with self.subTest(status=status):
                self.assertIn(f'.status-{status}', source)
                for kind in ('ink', 'bg', 'border'):
                    self.assertIn(f'--status-{status}-{kind}:', source)
        self.assertIn('font-variant-numeric: tabular-nums', source)
        self.assertIn(':focus-visible', source)

    def test_sidebar_projects_public_labels_and_integer_counts(self):
        source = (ROOT / 'templates/base.html').read_text()
        sidebar = re.search(r'<aside\b[^>]*>.*?</aside>', source, re.S)[0]
        badge = re.search(r'<span class="desk-nav-count">.*?</span>\s*{{ item.badge }}</span>', sidebar, re.S)
        self.assertIsNotNone(badge)
        fields = re.findall(r'{{\s*(\w+(?:\.\w+)?)\s*}}', sidebar)
        self.assertTrue({'item.badge', 'item.badge_label'}.issubset(fields))
        self.assertLessEqual(set(fields), {'workspace_home', 'group.title', 'item.url',
                                          'item.label', 'item.badge', 'item.badge_label', 'environment_label'})

    def test_native_confirmation_keeps_tokens_steps_and_submit_controls(self):
        maintenance = (ROOT / 'templates/accounts/clinic_maintenance.html').read_text()
        mfa = (ROOT / 'templates/accounts/mfa.html').read_text()
        self.assertIn('name="phase" value="confirm"', maintenance)
        self.assertIn('{{ confirm.as_div }}', maintenance)
        self.assertIn('name="phase" value="{{ phase }}"', mfa)
        self.assertIn('{% if admin_reset %}{% workspace_token %}{% endif %}', mfa)
        for template in (maintenance, mfa):
            self.assertIn('{% csrf_token %}', template)
            self.assertIn('type="submit"', template)
            self.assertIn('form-grid-2', template)
            self.assertIn("'components/_change_steps.html'", template)

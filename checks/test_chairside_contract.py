from pathlib import Path
import re
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ChairsideContracts(unittest.TestCase):
    def test_only_existing_clinical_pages_opt_in(self):
        names = {'encounter_workspace.html', 'plan_detail.html'}
        found = {path.name for path in (ROOT / 'templates/clinical').glob('*.html')
                 if "include 'clinical/_chairside.html'" in path.read_text()}
        self.assertEqual(found, names)
        for name in names:
            self.assertIn('data-chairside-root', (ROOT / 'templates/clinical' / name).read_text())

    def test_presentation_is_hidden_without_script_and_is_display_only(self):
        markup = (ROOT / 'templates/clinical/_chairside.html').read_text()
        self.assertRegex(markup, r'<button type="button"[^>]*data-chairside-open hidden')
        self.assertRegex(markup, r'<dialog[^>]*data-chairside-panel[^>]* hidden')
        self.assertNotRegex(markup, r'(<form|<input|<textarea|<select|href="https?://|src="https?://)')
        self.assertNotIn('draft.payload', markup)
        styles = (ROOT / 'static/chairside_mode.css').read_text()
        self.assertRegex(styles, r'\[data-chairside-open\]\[hidden\][^{}]*\{[^}]*display: none')
        self.assertRegex(styles, r'@media print\s*\{[^}]*\.chairside-presentation[^}]*display: none')

    def test_local_controller_has_no_network_or_record_writes(self):
        script = ROOT / 'static/chairside_mode.js'
        result = subprocess.run(['node', '--check', str(script)], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIsNone(re.search(r'fetch\s*\(|XMLHttpRequest|sendBeacon|requestSubmit|\.submit\s*\(', script.read_text()))
        self.assertIn('showModal()', script.read_text())
        self.assertIn('trigger.focus({preventScroll: true})', script.read_text())

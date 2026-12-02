"""Exercise clinical draft interactions without a database or a browser."""
from pathlib import Path
import subprocess
import unittest


class ProfessionalClinicalScriptTests(unittest.TestCase):
    def test_live_dental_markers_and_default_phrase_destination(self):
        script = Path(__file__).with_name('test_ux_professional_clinical_node.cjs')
        result = subprocess.run(['node', str(script)], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

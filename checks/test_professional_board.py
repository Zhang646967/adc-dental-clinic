"""Run real calendar and barcode scripts with controlled DOM events."""
from pathlib import Path
import subprocess
import unittest


class ProfessionalBoardScriptTests(unittest.TestCase):
    def test_calendar_filter_and_barcode_locator_remain_local(self):
        script = Path(__file__).resolve().with_name('test_professional_board_node.cjs')
        result = subprocess.run(['node', str(script)], capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

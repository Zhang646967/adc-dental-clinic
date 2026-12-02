"""Run the deployed command palette script against supported platform hints."""
import subprocess
import unittest
from pathlib import Path


class ProfessionalCommandPaletteTests(unittest.TestCase):
    def test_keyboard_labels_and_slash_follow_the_platform_and_edit_context(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(['node', 'checks/test_professional_command_palette_node.cjs'], cwd=root,
                                capture_output=True, text=True, timeout=20, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

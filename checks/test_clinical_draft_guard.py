"""Validate progressive draft warnings with the actual browser script."""
import subprocess
import unittest
from pathlib import Path


class ClinicalDraftGuardTests(unittest.TestCase):
    def test_navigation_guard_tracks_only_marked_editing_forms(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(['node', 'checks/test_clinical_draft_guard_node.cjs'], cwd=root,
                                capture_output=True, text=True, timeout=20, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

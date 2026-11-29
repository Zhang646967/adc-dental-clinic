import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ProductionDockerignoreTests(unittest.TestCase):
    def test_source_and_review_material_is_outside_the_runtime_context(self):
        rules = (ROOT / '.dockerignore').read_text(encoding='utf-8').splitlines()
        excluded = {'docs/', 'history/', '课程报告/', 'tests/', 'checks/', 'clients/',
                    'specs/', '.agents/', '.specify/', 'evidence_v09a4/', '*.drawio', '*.docx'}
        self.assertTrue(excluded.issubset(rules))
        for folder in ('clinical', 'clinical/fonts', 'insurance', 'insurance/policy_sources'):
            self.assertNotIn(folder + '/', rules)
            self.assertNotIn(folder, rules)
        for asset in ('clinical/fonts/NotoSansSC-Regular.ttf',
                      'insurance/policy_sources/hunan-oral-2026.json',
                      'insurance/policy_sources/hunan-oral-2026.word.bin'):
            self.assertTrue((ROOT / asset).is_file(), asset)

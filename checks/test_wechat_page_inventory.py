import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / 'clients/wechat'


class WechatPageInventoryTests(unittest.TestCase):
    def test_readme_page_count_matches_registration(self):
        app = json.loads((ROOT / 'miniprogram/app.json').read_text(encoding='utf-8'))
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        counts = re.findall(r'包含\s+(\d+)\s+个页面', readme)
        self.assertEqual(counts, [str(len(app['pages']))])

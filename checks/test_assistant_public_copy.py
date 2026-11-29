import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class AssistantPublicCopyTests(unittest.TestCase):
    def test_retired_terminology_is_absent_from_product_sources(self):
        retired = ('大字简明模式', '课程演示的预约单位', '单次演示接诊')
        suffixes = {'.py', '.html', '.js', '.json', '.wxml', '.wxss', '.css'}
        found = []
        for directory in ('assistants', 'care', 'portal', 'templates', 'clients/wechat'):
            for path in (ROOT / directory).rglob('*'):
                if path.suffix not in suffixes or not path.is_file():
                    continue
                source = path.read_text(encoding='utf-8')
                found.extend((str(path.relative_to(ROOT)), phrase) for phrase in retired if phrase in source)
        self.assertEqual(found, [])

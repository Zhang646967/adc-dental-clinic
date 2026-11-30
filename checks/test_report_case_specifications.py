"""Contract checks for the publication's numbered use cases and shared appendix."""

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1] / "docs" / "report-source"
SOURCE = ROOT / "REPORT.md"
INDEX = ROOT / "acceptance" / "用例目录.json"
SPEC = importlib.util.spec_from_file_location(
    "report_case_specifications", ROOT / "acceptance" / "case_specifications.py",
)
CASES = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CASES)


class ReportCaseSpecificationsTests(unittest.TestCase):
    def test_current_catalogue_has_six_fields_and_shared_item_is_last(self):
        records = CASES.read_cases(SOURCE, INDEX)
        self.assertEqual(len(records), 177)
        self.assertEqual(tuple(row["id"] for row in records[:-1]), CASES.USE_CASE_IDS)
        self.assertNotIn("SU-20", {row["id"] for row in records})
        for record in records[:-1]:
            self.assertEqual(tuple(name for name, _ in record["rows"]), CASES.USE_CASE_FIELDS)
            self.assertTrue(all(value for _, value in record["rows"]))
        shared = records[-1]
        self.assertEqual((shared["id"], shared["group"]), ("SF-01", "D"))
        self.assertEqual(tuple(name for name, _ in shared["rows"]), CASES.SHARED_FIELDS)

    def test_layout_fields_are_mandatory_in_all_three_numbered_appendices(self):
        source = SOURCE.read_text()
        for number in ("SU-01", "SU-26", "SU-148"):
            with self.subTest(case=number), tempfile.TemporaryDirectory() as directory:
                start = source.index("#### " + number + "　")
                column = source.index("| 前置条件 | ", start)
                end = source.index("\n", column)
                changed = Path(directory) / "REPORT.md"
                changed.write_text(source[:column] + source[end + 1:])
                with self.assertRaisesRegex(ValueError, rf"{number} has missing"):
                    CASES.read_cases(changed, INDEX)

    def test_stale_index_title_is_rejected(self):
        index = json.loads(INDEX.read_text())
        index[0]["title"] = "旧标题"
        with tempfile.TemporaryDirectory() as directory:
            changed = Path(directory) / "用例目录.json"
            changed.write_text(json.dumps(index, ensure_ascii=False))
            with self.assertRaisesRegex(ValueError, "index and report differ"):
                CASES.read_cases(SOURCE, changed)

    def test_empty_field_is_rejected(self):
        source = SOURCE.read_text()
        start = source.index("#### SU-177　")
        field = source.index("| 最低保证与权限边界 | ", start)
        end = source.index("\n", field)
        with tempfile.TemporaryDirectory() as directory:
            changed = Path(directory) / "REPORT.md"
            changed.write_text(source[:field] + "| 最低保证与权限边界 | |" + source[end:])
            with self.assertRaisesRegex(ValueError, "SU-177 has an incomplete field"):
                CASES.read_cases(changed, INDEX)


if __name__ == "__main__":
    unittest.main()

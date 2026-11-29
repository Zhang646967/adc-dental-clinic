"""Local print assets and opt-in view coverage."""
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
DOCUMENT_TEMPLATES = {
    'prescription': ('clinical/prescription_detail.html',),
    'consent': ('clinical/consent.html',),
    'plan': ('clinical/plan_detail.html', 'portal/plan.html'),
    'report': ('clinical/examination_detail.html', 'portal/examination_report.html'),
    'invoice': ('care/invoice.html',),
    'visit': ('visit_detail.html', 'portal/visit.html'),
}


class MedicalPrintContractTests(unittest.TestCase):
    def test_six_document_types_keep_the_print_control_scoped_to_details(self):
        for kind, names in DOCUMENT_TEMPLATES.items():
            for name in names:
                with self.subTest(kind=kind, template=name):
                    source = (ROOT / 'templates' / name).read_text()
                    self.assertIn('data-medical-print', source)
                    self.assertIn('components/medical_print_header.html', source)
                    self.assertIn('components/medical_print_signatures.html', source)

    def test_print_assets_use_the_existing_local_script_and_base_layouts(self):
        for name in ('base.html', 'portal/base.html'):
            with self.subTest(template=name):
                base = (ROOT / 'templates' / name).read_text()
                self.assertIn("{% static 'print-medical.css' %}", base)
                self.assertIn("{% static 'experience.js' %}", base)
        css = (ROOT / 'static/print-medical.css').read_text()
        self.assertRegex(css, r'@page medical-document\s*{\s*size: auto;\s*margin: 14mm 12mm;')
        for value in ('@media print', '[data-medical-print]', 'tabular-nums', 'break-inside: avoid'):
            self.assertIn(value, css)
        self.assertNotRegex(css, r'https?://|@import|url\(')
        javascript = (ROOT / 'static/experience.js').read_text()
        self.assertNotRegex(javascript, r'\b(fetch|XMLHttpRequest|sendBeacon)\s*\(')
        self.assertIn('window.print()', javascript)

    def test_shared_components_receive_only_document_metadata_and_blank_signatures(self):
        components = ROOT / 'templates/components'
        header = (components / 'medical_print_header.html').read_text()
        self.assertRegex(header, r'<button [^>]*type="button" hidden>打印本单</button>')
        self.assertEqual(set(re.findall(r'{{\s*(\w+)', header)), {
            'clinic', 'title', 'reference_label', 'reference', 'revision', 'document_status',
        })
        line = (components / 'medical_print_signature_line.html').read_text()
        self.assertEqual(re.findall(r'{{\s*(\w+)', line), ['label'])
        self.assertEqual(line.count('class="medical-print-line"'), 2)
        self.assertIn('日期', line)
        self.assertNotRegex(header + line, r'(?i)https?://|<input|<form|\bonclick\s*=|password|token')

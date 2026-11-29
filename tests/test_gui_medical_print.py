from django.template.loader import render_to_string
from django.test import SimpleTestCase


class MedicalPrintComponentsTests(SimpleTestCase):
    def test_header_renders_document_reference_and_unchanged_revision(self):
        page = render_to_string('components/medical_print_header.html', {
            'clinic': '江畔门诊', 'title': '检查报告 <校订版>', 'reference': 'EX-2', 'revision': 3,
            'document_status': '当前患者可查阅',
        })
        self.assertIn('江畔门诊', page)
        self.assertIn('检查报告 &lt;校订版&gt;', page)
        self.assertIn('<bdi>EX-2</bdi> · 第 3 版', page)
        self.assertIn('当前患者可查阅', page)
        self.assertIn('type="button" hidden>打印本单', page)

    def test_signatures_show_only_requested_role_labels_and_blank_date_lines(self):
        page = render_to_string('components/medical_print_signatures.html', {
            'clinician': '医师签字', 'patient_signer': '患者签字',
        })
        self.assertIn('医师签字', page)
        self.assertIn('患者签字', page)
        self.assertNotIn('药师签字', page)
        self.assertEqual(page.count('>日期<'), 2)
        self.assertEqual(page.count('class="medical-print-line"'), 4)

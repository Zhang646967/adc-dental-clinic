"""Professional clinical UX keeps authorized sources, versions and safety states."""
from django.test import TransactionTestCase, override_settings
from django.urls import reverse
from django.utils.html import escape

from clinical.banner import _allergy
from clinical.document_models import ClinicalDocumentVersion
from patients.models import Patient, PatientAllergy
from registry.models import Allergy
from tests.test_clinical_documents import DocumentFixture
from tests.workspace_client import WorkspaceClient


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class ProfessionalClinicalUXTests(DocumentFixture, TransactionTestCase):
    def setUp(self):
        self.setup_document()
        self.browser = WorkspaceClient()
        self.browser.force_login(self.doc)
        self.encounter_url = reverse('clinical_encounter', args=[self.v.pk])
        self.patient = self.v.patient

    def allergy_status(self, status):
        Patient.objects.filter(pk=self.patient.pk).update(allergy_status=status)
        self.patient.refresh_from_db()

    def link_allergen(self, code, name, *, active=True, patient=None):
        allergen = Allergy.objects.create(code=code, name=name)
        PatientAllergy.objects.create(patient=patient or self.patient, allergy=allergen, is_active=active)

    def banner(self, response):
        self.assertEqual(response.status_code, 200)
        return response.content.decode().split('<section class="patient-safety-banner"', 1)[1].split('</section>', 1)[0]

    def test_active_sorted_allergens_show_in_two_queries_and_respect_host_access(self):
        self.allergy_status('KNOWN')
        self.link_allergen('UX30', 'C 青霉素')
        self.link_allergen('UX10', 'A 乳胶')
        self.link_allergen('UX20', 'B 树脂')
        self.link_allergen('UX00', '0 停用条目', active=False)
        self.link_allergen('UX99', '非本次患者信息', patient=self.p2)
        with self.assertNumQueries(2):
            badges = _allergy(self.v)
        self.assertEqual(badges, [('danger', '已知过敏：A 乳胶、B 树脂、C 青霉素', ''), ('warn', '尚未复核过敏史', '')])
        banner = self.banner(self.browser.get(self.encounter_url))
        self.assertIn('data-safety-allergy="danger">已知过敏：A 乳胶、B 树脂、C 青霉素</span>', banner)
        self.assertNotIn('停用条目', banner)
        self.assertNotIn('非本次患者信息', banner)
        self.browser.force_login(self.front)
        self.assertNotContains(self.browser.get(self.encounter_url), 'A 乳胶', status_code=403)

    def test_badge_truncates_only_visible_text_and_escapes_full_list(self):
        self.allergy_status('KNOWN')
        for code, name in (('A', 'A 乳胶'), ('B', 'B 青霉素'), ('C', 'C 树脂')):
            self.link_allergen(code, name)
        fourth = 'D "<svg onload=alert(1)>"'
        self.link_allergen('D', fourth)
        banner = self.banner(self.browser.get(self.encounter_url))
        self.assertIn(f'title="A 乳胶、B 青霉素、C 树脂、{escape(fourth)}"', banner)
        self.assertIn('>已知过敏：A 乳胶、B 青霉素、C 树脂 等 4 项</span>', banner)
        self.assertNotIn('<svg onload=alert(1)>', banner)

    def test_known_without_detail_and_reviewed_no_known_keep_existing_badges(self):
        self.allergy_status('KNOWN')
        banner = self.banner(self.browser.get(self.encounter_url))
        self.assertIn('data-safety-allergy="danger">已知过敏</span>', banner)
        self.assertIn('data-safety-allergy="warn">尚未复核过敏史</span>', banner)
        self.review()
        banner = self.banner(self.browser.get(self.encounter_url))
        self.assertIn('data-safety-allergy="ok">已核对无已知过敏</span>', banner)
        self.assertNotIn('data-safety-allergy="danger"', banner)
        self.assertNotIn('data-safety-allergy="warn"', banner)

    def test_confirmed_document_uses_local_print_shell_without_mutation(self):
        self.close_care()
        self.save()
        version = self.confirm_doc()
        url = reverse('clinical_document_print', args=[self.v.pk])
        with self.settings(ADC_READ_ONLY=True):
            response = self.browser.get(url, {'revision': version.revision})
        self.assertContains(response, 'data-medical-print')
        self.assertContains(response, 'class="medical-print-heading"')
        self.assertContains(response, 'type="button" hidden>打印本单</button>')
        self.assertContains(response, '<noscript><p class="no-print">可使用浏览器的打印功能。</p></noscript>', html=True)
        self.assertContains(response, 'class="medical-print-signatures"')
        self.assertContains(response, '患者或经授权的医疗代理签字')
        self.assertContains(response, f'第 {version.revision} 版')
        self.assertContains(response, version.content_digest)
        self.assertContains(response, '不含机构印章或可靠电子签名验证结论')
        self.assertContains(response, 'PRIVATE_DOCUMENT_DIAGNOSIS')
        self.assertNotRegex(response.content.decode(), r'<(?:script|link|img|source)\b[^>]*(?:src|href)="(?:https?:)?//')
        self.assertEqual(ClinicalDocumentVersion.objects.get().content_digest, version.content_digest)
        self.browser.force_login(self.front)
        self.assertNotContains(self.browser.get(url), 'PRIVATE_DOCUMENT_DIAGNOSIS', status_code=403)

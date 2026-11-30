"""Authorized HTML projections for employee navigation, chart phrases and batch searches."""
from uuid import uuid4

from django.test import TransactionTestCase, override_settings
from django.urls import reverse

from clinical import encounters
from clinical.models import ClinicalDraft
from clinical.pharmacy_models import DispenseMovement
from supplies.models import SterilePack, StockMovement
from tests.test_supply_trace import SupplyFixture
from tests.workspace_client import WorkspaceClient


@override_settings(ADC_CLINICAL_SYNTHETIC=True, ADC_PRESCRIPTION_REHEARSAL=True,
                   ADC_DISPENSING_REHEARSAL=True, ADC_STOCK_REHEARSAL=True)
class StaffQuickToolsTests(SupplyFixture, TransactionTestCase):
    def setUp(self):
        self.setup_supplies()
        self.browser = WorkspaceClient()

    def open(self, user, route, *args):
        self.browser.force_login(user)
        return self.browser.get(reverse(route, args=args))

    def test_palette_requires_an_active_employee_workspace(self):
        anonymous = self.client.get(reverse('login'))
        self.assertNotContains(anonymous, 'command-palette.js')
        self.assertNotContains(self.open(self.patient, 'portal_home'), 'data-command-open')
        employee = self.open(self.front, 'visits')
        self.assertContains(employee, 'data-command-open')
        self.assertContains(employee, 'id="workspace-navigation"')
        self.assertNotContains(employee, 'clinical-phrases.js')
        self.assertNotContains(employee, 'barcode-focus.js')

    def test_phrases_require_editable_doctor_form_and_no_read_only_mode(self):
        url = reverse('clinical_encounter', args=[self.visit.pk])
        self.assertNotContains(self.open(self.doc, 'clinical_encounter', self.visit.pk), 'data-clinical-phrases')
        head = self.visit.clinical_encounter
        encounters.change_draft(actor=self.doc, visit_id=self.visit.pk, expected_revision=head.revision,
                                operation_id=uuid4(), action='BEGIN_AMEND',
                                fields={'reason': '补充记录所见，保留已经确认的检查。'})
        saved = list(ClinicalDraft.objects.values_list('pk', 'payload'))
        page = self.browser.get(url)
        self.assertContains(page, 'data-phrase="', count=6)
        self.assertContains(page, 'clinical-draft-guard.js')
        self.assertNotContains(self.browser.get(url, {'revision': 1}), 'data-clinical-phrases')
        with self.settings(ADC_READ_ONLY=True):
            self.assertNotContains(self.browser.get(url), 'data-clinical-phrases')
        denied = self.open(self.front, 'clinical_encounter', self.visit.pk)
        self.assertNotContains(denied, 'data-clinical-phrases', status_code=403)
        self.assertEqual(list(ClinicalDraft.objects.values_list('pk', 'payload')), saved)

    def test_scannable_rows_follow_stock_scope_without_changing_business_records(self):
        line = self.priced()
        drug_lot = self.receive(self.drug, actor=self.rx_user, code='G7-DRUG').lot
        self.receive(self.material, code='G7-MATERIAL')
        self.pack(code='G7-PACK')
        self.perform('ISSUE', line_id=line.pk, quantity=1, lot_id=drug_lot.pk)
        models = (StockMovement, DispenseMovement, SterilePack)
        before = [model.objects.count() for model in models]
        pharmacy = self.open(self.rx_user, 'dispensing_detail', self.case.pk)
        self.assertContains(pharmacy, 'data-barcode-code="G7-DRUG"', count=2)
        self.assertNotContains(pharmacy, 'G7-MATERIAL')
        stock = self.open(self.manager, 'stock_queue')
        self.assertContains(stock, 'data-barcode-code="G7-MATERIAL"')
        self.assertNotContains(stock, 'data-barcode-code="G7-DRUG"')
        packs = self.open(self.nurse, 'sterile_packs')
        self.assertContains(packs, 'data-barcode-code="G7-PACK"')
        with self.settings(ADC_READ_ONLY=True):
            self.assertContains(self.browser.get(reverse('sterile_packs')), 'data-barcode-finder')
        denied = self.open(self.front, 'stock_queue')
        self.assertNotContains(denied, 'barcode-focus.js', status_code=403)
        self.assertEqual([model.objects.count() for model in models], before)

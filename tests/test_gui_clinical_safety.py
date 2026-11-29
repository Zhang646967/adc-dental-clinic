from uuid import uuid4

from django.test import TransactionTestCase, override_settings
from django.urls import reverse

from care.models import Invoice
from clinical import encounters
from clinical.models import ClinicalDraft
from clinical.plan_models import PlanDraft
from tests.test_treatment_continuity import PlanFixture
from tests.workspace_client import WorkspaceClient


@override_settings(ADC_CLINICAL_SYNTHETIC=True)
class ChairsideWorkspaceTests(PlanFixture, TransactionTestCase):
    def setUp(self):
        self.setup_plan()
        self.browser = WorkspaceClient()
        self.browser.force_login(self.doc)

    def presentation(self, response):
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        dialog = body.split('<dialog class="chairside-presentation"', 1)[1].split('</dialog>', 1)[0]
        self.assertIn('data-chairside-panel data-dental-scope hidden', dialog)
        self.assertIn('data-chairside-open hidden', body)
        self.assertIn('data-dental-presentation', dialog)
        self.assertIn(self.v.patient.name, dialog)
        self.assertNotIn(self.v.patient.patient_no, dialog)
        self.assertNotIn(self.v.visit_no, dialog)
        self.assertNotIn('<form', dialog)
        self.assertNotIn('data-dental-editable', dialog)
        self.assertNotIn('data-dental-fill', dialog)
        self.assertNotIn('data-dental-insert', dialog)
        self.assertNotIn('patient-safety-tabs', dialog)
        return dialog

    def test_encounter_presentation_excludes_drafts_and_history_sources(self):
        url = reverse('clinical_encounter', args=[self.v.pk])
        confirmed = self.presentation(self.browser.get(url))
        self.assertIn('PRIVATE_PLAN_EXAM', confirmed)
        self.assertNotIn('PRIVATE_PLAN_CHIEF', confirmed)
        head = self.v.clinical_encounter
        encounters.change_draft(actor=self.doc, visit_id=self.v.pk, expected_revision=head.revision,
                                operation_id=uuid4(), action='BEGIN_AMEND',
                                fields={'reason': '院内暂存更正原因，本次不展示给患者。'})
        draft = self.presentation(self.browser.get(url))
        self.assertIn('打开已确认的检查版本', draft)
        self.assertNotIn('院内暂存更正原因', draft)
        self.assertNotIn('PRIVATE_PLAN_EXAM', draft)
        self.assertIn('PRIVATE_PLAN_EXAM', self.presentation(self.browser.get(url, {'revision': 1})))
        self.assertTrue(ClinicalDraft.objects.filter(encounter=head).exists())

    def test_plan_presentation_reuses_confirmed_steps_and_preserves_pending_draft(self):
        plan = self.new_plan(estimated_unit_price=None)
        self.publish_plan(plan)
        self.command(plan, 'BEGIN_AMEND', reason='院内暂存更正原因，本次不展示给患者。')
        self.command(plan, 'NOTES', summary='PENDING_PLAN_PRIVATE_DRAFT')
        dialog = self.presentation(self.browser.get(reverse('clinical_plan_detail', args=[self.v.pk, plan.pk])))
        self.assertIn('PRIVATE_PLAN_SUMMARY', dialog)
        self.assertIn('PRIVATE_PLAN_STEP', dialog)
        self.assertIn('费用待评估', dialog)
        self.assertIn('互斥选项分别估算', dialog)
        self.assertRegex(dialog, r'data-dental-tooth="16"[^>]*data-dental-marks="plan"')
        self.assertNotIn('PENDING_PLAN_PRIVATE_DRAFT', dialog)
        self.assertNotIn('院内暂存更正原因', dialog)
        self.assertTrue(PlanDraft.objects.filter(plan=plan).exists())
        self.assertFalse(Invoice.objects.exists())

    def test_no_chairside_projection_for_other_roles_or_patient_pages(self):
        plan = self.new_plan()
        self.publish_plan(plan)
        self.browser.force_login(self.front)
        denied = self.browser.get(reverse('clinical_plan_detail', args=[self.v.pk, plan.pk]))
        self.assertNotContains(denied, 'data-chairside-panel', status_code=403)
        self.browser.force_login(self.patient_user)
        patient = self.browser.get(reverse('portal_plan', args=[plan.pk]))
        self.assertNotContains(patient, 'data-chairside-panel')

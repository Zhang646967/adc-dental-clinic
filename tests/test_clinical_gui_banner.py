"""HTTP checks of patient-safety facts and links against PostgreSQL fixtures."""
from datetime import timedelta
from html.parser import HTMLParser
from uuid import uuid4

from django.test import TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import RoleAssignment, UserAccount
from care.models import VisitRecordVersion
from patients.models import Patient
from registry.models import Allergy, ClinicModuleActivation
from scheduling.models import AvailabilitySlot, Visit
from supplies.models import NursingDuty
from tests.test_dispensing import DispensingFixture
from tests.test_examination_reports import ExaminationFixture
from tests.workspace_client import WorkspaceClient


class BannerHTML(HTMLParser):
    def __init__(self, response):
        super().__init__()
        self.banner = False
        self.found = False
        self.hrefs = []
        self.text = []
        self.classes = []
        self.feed(response.content.decode())

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'section' and attrs.get('class') == 'patient-safety-banner':
            self.banner = self.found = True
        if self.banner:
            self.classes.extend(attrs.get('class', '').split())
            if tag == 'a':
                self.hrefs.append(attrs['href'])

    def handle_data(self, data):
        if self.banner:
            self.text.append(data.strip())

    def handle_endtag(self, tag):
        if tag == 'section':
            self.banner = False


class BannerAssertions:
    def read_banner(self, client, route, *args):
        response = client.get(reverse(route, args=args))
        self.assertEqual(response.status_code, 200, route)
        banner = BannerHTML(response)
        self.assertTrue(banner.found, route)
        return banner

    def assert_accessible_links(self, client, banner):
        for href in banner.hrefs:
            self.assertEqual(client.get(href).status_code, 200, href)


@override_settings(ADC_CLINICAL_SYNTHETIC=True, ADC_PRESCRIPTION_REHEARSAL=False)
class ClinicalBannerTests(BannerAssertions, ExaminationFixture, TransactionTestCase):
    def setUp(self):
        self.setup_examinations()
        self.staff = self.web_client(self.doc)

    def test_same_name_only_counts_active_patients_associated_with_visit_clinic(self):
        patient = self.v.patient
        similar = Patient.objects.create(
            name=patient.name, date_of_birth=patient.date_of_birth,
            created_in_clinic=self.b, phone='EXAMPLE-555-2121', emergency_name='PRIVATE_CONTACT',
        )
        case = self.read_banner(self.staff, 'clinical_encounter', self.v.pk)
        self.assertNotIn('同名患者 · 请核对完整编号', case.text)
        self.assertIn(patient.patient_no[-8:], case.text)
        self.assertNotIn(patient.patient_no, case.text)
        similar.created_in_clinic_id = self.a.pk
        similar.is_active = False
        similar.save(update_fields=['created_in_clinic', 'is_active'])
        inactive = self.read_banner(self.staff, 'clinical_encounter', self.v.pk)
        self.assertNotIn('同名患者 · 请核对完整编号', inactive.text)
        similar.is_active = True
        similar.save(update_fields=['is_active'])
        case = self.read_banner(self.staff, 'clinical_encounter', self.v.pk)
        self.assertIn('同名患者 · 请核对完整编号', case.text)
        self.assertIn('status-danger', case.classes)
        self.assertNotIn(similar.patient_no[-8:], case.text)
        self.assertNotIn('EXAMPLE-555-2121', case.text)
        self.assertNotIn('PRIVATE_CONTACT', case.text)
        self.assertFalse(BannerHTML(self.front_web.get(
            reverse('clinical_encounter', args=[self.v.pk]))).found)
        self.assertFalse(BannerHTML(self.web.get(reverse('portal_visit', args=[self.v.pk]))).found)

    def test_unknown_reviewed_allergy_and_stale_review_are_distinct(self):
        from care.services import review_allergies
        from patients.services import update_allergies

        initial = self.read_banner(self.staff, 'care_workspace', self.v.pk)
        self.assertIn('尚未复核过敏史', initial.text)
        self.assertIn('status-warn', initial.classes)
        self.assertNotIn('已核对无已知过敏', initial.text)
        self.review()
        reviewed = self.read_banner(self.staff, 'care_complete', self.v.pk)
        self.assertIn('已核对无已知过敏', reviewed.text)
        self.assertIn('status-ok', reviewed.classes)
        self.assertNotIn('尚未复核过敏史', reviewed.text)
        allergy = Allergy.objects.create(code='GUI-ALLERGY', name='PRIVATE_ALLERGEN')
        self.v.refresh_from_db()
        review_allergies(actor=self.doc, visit_id=self.v.pk, expected_version=self.v.lock_version,
                         patient_version=self.v.patient.allergy_info_version, status='KNOWN',
                         allergy_ids=[allergy.pk])
        known = self.read_banner(self.staff, 'clinical_encounter', self.v.pk)
        self.assertIn('已知过敏：PRIVATE_ALLERGEN', known.text)
        self.assertIn('status-danger', known.classes)
        self.assertNotIn('尚未复核过敏史', known.text)
        for client, route in ((self.front_web, 'clinical_encounter'), (self.web, 'portal_visit')):
            with self.subTest(without_clinical_banner=route):
                response = client.get(reverse(route, args=[self.v.pk]))
                self.assertFalse(BannerHTML(response).found)
                self.assertNotIn(b'PRIVATE_ALLERGEN', response.content)
        other = Allergy.objects.create(code='GUI-ALLERGY-NEW', name='PRIVATE_OTHER_ALLERGEN')
        patient = Patient.objects.get(pk=self.v.patient_id)
        update_allergies(actor=self.front, patient_id=patient.pk, clinic_id=self.a.pk,
                         expected_version=patient.allergy_info_version, status='KNOWN',
                         allergy_ids=[allergy.pk, other.pk])
        changed = self.read_banner(self.staff, 'clinical_encounter', self.v.pk)
        self.assertIn('已知过敏：PRIVATE_ALLERGEN、PRIVATE_OTHER_ALLERGEN', changed.text)
        self.assertIn('尚未复核过敏史', changed.text)

    def test_doctor_core_pages_render_and_links_stay_within_clinical_scope(self):
        plan = self.new_plan()
        step = self.publish_plan(plan).steps.get()
        order = self.open_order()
        for route, args in [
            ('clinical_encounter', [self.v.pk]), ('clinical_document', [self.v.pk]),
            ('clinical_plans', [self.v.pk]), ('clinical_plan_detail', [self.v.pk, plan.pk]),
            ('clinical_consent', [self.v.pk, step.pk]), ('clinical_actual', [self.v.pk]),
            ('clinical_examination_visit', [self.v.pk]), ('clinical_examination', [order.pk]),
            ('clinical_archive', [self.v.pk]), ('care_workspace', [self.v.pk]), ('care_complete', [self.v.pk]),
        ]:
            with self.subTest(route=route):
                banner = self.read_banner(self.staff, route, *args)
                self.assertNotIn(reverse('prescription_visit', args=[self.v.pk]), banner.hrefs)
                self.assertIn('方案／同意', banner.text)
        self.assert_accessible_links(self.staff, banner)
        independent = self.read_banner(self.web_client(self.reviewer), 'clinical_examination', order.pk)
        self.assertEqual(independent.hrefs, [])
        self.assertEqual(self.web_client(self.reviewer).get(reverse('clinical_encounter', args=[self.v.pk])).status_code, 404)

    def test_encounter_draft_keeps_form_names_and_posting_security(self):
        from clinical import encounters

        client = WorkspaceClient(enforce_csrf_checks=True)
        client.force_login(self.doc)
        # Create a working copy through the existing amendment command.
        self.v.refresh_from_db()
        head = self.v.clinical_encounter
        encounters.change_draft(actor=self.doc, visit_id=self.v.pk, expected_revision=head.revision,
            operation_id=uuid4(), action='BEGIN_AMEND', fields={'reason': '核对本次记录的更正依据'})
        path = reverse('clinical_encounter', args=[self.v.pk])
        page = client.get(path)
        self.assertContains(page, 'data-clinical-edit')
        self.assertContains(page, 'name="workspace_token"')
        self.assertContains(page, 'name="csrfmiddlewaretoken"')
        self.assertContains(page, 'name="patient_binding"')
        initial = page.context['notes_form'].initial
        values = dict({key: value for key, value in initial.items() if value is not None}, action='NOTES',
                      chief_complaint='已核对本次就诊信息', history='', amendment_reason='核对本次记录的更正依据')
        self.assertEqual(client.post(path, values).status_code, 403)
        csrf = client.cookies['csrftoken'].value
        self.assertEqual(client.post(path, dict(values, csrfmiddlewaretoken=csrf, workspace_token='')).status_code, 409)
        self.assertEqual(client.post(path, dict(values, csrfmiddlewaretoken=csrf)).status_code, 302)
        self.assertContains(client.get(path), '已核对本次就诊信息')
        self.assertFalse(VisitRecordVersion.objects.filter(visit=self.v, state='PUBLISHED').exists())


@override_settings(ADC_CLINICAL_SYNTHETIC=True, ADC_PRESCRIPTION_REHEARSAL=True,
                   ADC_DISPENSING_REHEARSAL=True, ADC_STOCK_REHEARSAL=True)
class PharmacyNursingBannerTests(BannerAssertions, DispensingFixture, TransactionTestCase):
    def setUp(self):
        self.setup_dispensing()

    def test_prescribing_tab_respects_explicit_clinic_activation(self):
        client = WorkspaceClient()
        client.force_login(self.doc)
        prescription = reverse('prescription_visit', args=[self.visit.pk])
        enabled = self.read_banner(client, 'clinical_encounter', self.visit.pk)
        self.assertIn(prescription, enabled.hrefs)
        self.read_banner(client, 'prescription_visit', self.visit.pk)
        ClinicModuleActivation.objects.create(clinic=self.a, module_code='PRESCRIPTION',
            operating_mode='DISABLED', requested_by=self.tech, reviewed_by=self.reviewer,
            reason='核对本店暂停处方入口', operation_id=uuid4())
        closed = self.read_banner(client, 'clinical_encounter', self.visit.pk)
        self.assertNotIn(prescription, closed.hrefs)
        self.assertEqual(client.get(prescription).status_code, 404)

    def test_pharmacist_sees_only_permitted_prescription_and_dispensing_links(self):
        client = WorkspaceClient()
        client.force_login(self.rx_user)
        detail = reverse('prescription_detail', args=[self.case.pk])
        dispensing = reverse('dispensing_detail', args=[self.case.pk])
        preview = self.read_banner(client, 'prescription_detail', self.case.pk)
        self.assertEqual(preview.hrefs, [detail])
        self.assertNotIn('PRIVATE_EXAMINATION_NOT_FOR_PHARMACY', preview.text)
        self.assertEqual(client.get(dispensing).status_code, 404)
        self.approve()
        approved = self.read_banner(client, 'dispensing_detail', self.case.pk)
        self.assertEqual(approved.hrefs, [detail, dispensing])
        self.assert_accessible_links(client, approved)
        self.assertEqual(client.get(reverse('clinical_encounter', args=[self.visit.pk])).status_code, 403)

    def test_nurse_cannot_use_clinical_tabs_or_read_other_store(self):
        nurse = UserAccount.objects.create_user(username='isolated_gui_nurse')
        RoleAssignment.objects.create(user=nurse, role='NURSE', scope_kind='CLINIC', clinic=self.a)
        now = timezone.now()
        NursingDuty.objects.create(user=nurse, clinic=self.a, kind='EXECUTE', reference='GUI-EXECUTE',
                                   valid_from=now - timedelta(days=1), valid_until=now + timedelta(days=1))
        client = WorkspaceClient()
        client.force_login(nurse)
        nursing = reverse('nursing_detail', args=[self.visit.pk])
        banner = self.read_banner(client, 'nursing_detail', self.visit.pk)
        self.assertEqual(banner.hrefs, [nursing])
        self.assertEqual(client.get(reverse('prescription_detail', args=[self.case.pk])).status_code, 403)
        start = self.t + timedelta(days=2)
        slot = AvailabilitySlot.objects.create(clinic=self.b, dentist=self.d2, starts_at=start,
                                                ends_at=start + timedelta(hours=1))
        foreign = Visit.objects.create(clinic=self.b, dentist=self.d2, patient=self.p2, availability_slot=slot,
                                      scheduled_start=start, scheduled_end=start + timedelta(minutes=30))
        denied = client.get(reverse('nursing_detail', args=[foreign.pk]))
        self.assertEqual(denied.status_code, 404)
        self.assertFalse(BannerHTML(denied).found)

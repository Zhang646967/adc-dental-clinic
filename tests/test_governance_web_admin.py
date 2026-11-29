"""Real PostgreSQL and HTTP contracts for current-clinic maintenance."""
from datetime import date, timedelta
from html.parser import HTMLParser
from unittest.mock import patch

from django.db import IntegrityError, connection, transaction
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import RoleAssignment, UserAccount
from care.models import AuditEvent
from clinical.examination_access import current_duties
from clinical.examination_models import ExaminationDuty, ExaminationProject
from clinical.models import ClinicalReviewerAppointment, ProfessionalAuthorization
from clinical.prescription_access import active_duties
from clinical.prescription_models import PrescriptionCatalogueItem, PrescriptionDuty
from registry.models import Clinic, ClinicModuleActivation, ClinicModuleActivationRequest, Dentist
from scheduling.resource_models import BookingService, Department
from supplies.access import duties as active_nursing_duties
from supplies.catalogue_access import available_items
from supplies.models import NursingDuty, StockItem, StockItemAvailability, StockLot
from workspaces.context import SESSION_KEY
from workspaces.models import WorkspaceContext


class HiddenFields(HTMLParser):
    def __init__(self, response):
        super().__init__()
        self.values = {}
        self.feed(response.content.decode(response.charset))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'input' and attrs.get('type') == 'hidden' and attrs.get('name'):
            self.values[attrs['name']] = attrs.get('value', '')


@override_settings(ADC_CLINICAL_SYNTHETIC=False, ADC_READ_ONLY=False)
class GovernanceWebAdminTests(TransactionTestCase):
    PASSWORD = 'Isolated-clinic-maintenance-only-2026'
    MODULES = 'clinic_module_admin'
    EXAM = 'clinic_examination_admin'
    CATALOGUE = 'clinic_catalogue_admin'
    DUTIES = 'clinic_duties_admin'
    BASIS = '隔离验收用门店配置核对依据'
    DRUG = dict(code='FORM-D19', name='本店核验药品条目', strength='核验规格', dose_unit='份', unit='盒',
                route='ORAL', price='12.50')
    SUPPLY = dict(code='FORM-S19', name='本店核验耗材条目', unit='件', kind='MATERIAL')

    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql')
        self.a, self.b = self.clinic('WEB-A'), self.clinic('WEB-B')
        self.manager = self.user('web-manager', 'MANAGER', self.a)
        self.reviewer = self.user('web-reviewer', 'MANAGER', self.a)
        self.outsider = self.user('web-other-manager', 'MANAGER', self.b)
        self.front = self.user('web-frontdesk', 'FRONT_DESK', self.a)
        self.manager_client = self.browser(self.manager, 'MANAGER', self.a)
        self.review_client = self.browser(self.reviewer, 'MANAGER', self.a)
        self.other_client = self.browser(self.outsider, 'MANAGER', self.b)
        self.now = timezone.now().replace(microsecond=0)

    @staticmethod
    def clinic(code):
        return Clinic.objects.create(clinic_code=code, name=code, postal_address='隔离地址', supervisor_name='核验岗位',
                                     phone='00000', email='web-admin@example.test', area_sqm=50)

    def user(self, username, role, clinic=None, dentist=None):
        user = UserAccount.objects.create_user(username=username, password=self.PASSWORD, dentist=dentist)
        RoleAssignment.objects.create(user=user, role=role, clinic=clinic,
                                      scope_kind='CLINIC' if clinic else 'SELF_DENTIST')
        return user

    @staticmethod
    def browser(user, role, clinic):
        client = Client(enforce_csrf_checks=True)
        client.force_login(user)
        context = WorkspaceContext.objects.create(user=user, role=role, clinic=clinic, login_channel='STAFF')
        session = client.session
        session[SESSION_KEY] = str(context.pk)
        session.save()
        return client

    @staticmethod
    def project(clinic):
        department = Department.objects.create(clinic=clinic, code='CARE', name='核验科室')
        service = BookingService.objects.create(department=department, code='ASSESS', name='核验预约服务')
        return ExaminationProject.objects.create(service=service, code='RESULT', name=f'{clinic.clinic_code}独立项目',
                                                  operating_mode=ExaminationProject.Mode.SITE)

    def preview(self, client, route, flow, fields, *, expected=200):
        page = client.get(reverse(route), {'flow': flow})
        self.assertEqual(page.status_code, 200)
        form = HiddenFields(page).values
        response = client.post(reverse(route), {**form, 'flow': flow, 'phase': 'preview', **fields})
        self.assertEqual(response.status_code, expected)
        if expected != 200:
            self.assertNotIn('proposal_token', HiddenFields(response).values)
            return response
        preview = HiddenFields(response).values
        self.assertIn('proposal_token', preview)
        self.assertEqual(preview['flow'], flow)
        self.assertIn('no-store', response['Cache-Control'])
        return preview

    def confirm(self, client, route, fields, *, expected=302, **overrides):
        response = client.post(reverse(route), {**fields, 'phase': 'confirm', 'password': self.PASSWORD,
                                               'confirmed': 'on', **overrides})
        self.assertEqual(response.status_code, expected)
        if expected == 302:
            self.assertRedirects(response, reverse(route), fetch_redirect_response=False)
        return response

    def change(self, route, flow, fields, *, client=None):
        client = client or self.manager_client
        return self.confirm(client, route, self.preview(client, route, flow, fields))

    def module_request(self, mode, module='PRESCRIPTION'):
        return {'module_code': module, 'operating_mode': mode, 'reason': self.BASIS}

    def set_module(self, mode):
        self.change(self.MODULES, 'request', self.module_request(mode))
        row = ClinicModuleActivationRequest.objects.latest('pk')
        self.change(self.MODULES, 'review', {'request_id': row.pk, 'decision': 'approve'}, client=self.review_client)
        return row

    def term(self, actor, kind, project=None):
        fields = {'kind': kind, 'staff': actor.pk, 'start': (self.now - timedelta(hours=1)).isoformat(),
                  'end': (self.now + timedelta(days=1)).isoformat(), 'reference': 'ORG-APPT-2026'}
        if project:
            fields['project'] = project.pk
        return fields

    def test_every_route_enforces_current_role_csrf_and_read_only(self):
        front = self.browser(self.front, 'FRONT_DESK', self.a)
        pages = ((self.MODULES, 'request'), (self.EXAM, 'project'),
                 (self.CATALOGUE, 'ADD_SUPPLY'), (self.DUTIES, 'GRANT'))
        for route, flow in pages:
            with self.subTest(route=route):
                path = reverse(route)
                self.assertEqual(front.get(path).status_code, 403)
                manager_page = self.manager_client.get(path, {'flow': flow})
                self.assertEqual(manager_page.status_code, 200)
                self.assertIn('no-store', manager_page['Cache-Control'])
                form = HiddenFields(manager_page).values
                csrf_missing = {**form, 'flow': flow}
                del csrf_missing['csrfmiddlewaretoken']
                self.assertEqual(self.manager_client.post(path, csrf_missing).status_code, 403)
                with override_settings(ADC_READ_ONLY=True):
                    response = self.manager_client.get(path, {'flow': flow})
                    self.assertContains(response, '当前仅可查阅')
                    self.assertNotContains(response, '预览并核对')
                    self.assertEqual(self.manager_client.post(path, {**form, 'flow': flow}).status_code, 403)
        self.assertFalse(ClinicModuleActivationRequest.objects.exists())
        self.assertFalse(AuditEvent.objects.filter(event_type='CLINIC_MAINTENANCE_CONFIRMED').exists())

    def test_module_application_requires_password_and_independent_same_clinic_review(self):
        proposal = self.preview(self.manager_client, self.MODULES, 'request', self.module_request('PRODUCTION'))
        self.assertFalse(ClinicModuleActivationRequest.objects.exists())
        csrf_missing = dict(proposal)
        del csrf_missing['csrfmiddlewaretoken']
        self.confirm(self.manager_client, self.MODULES, csrf_missing, expected=403)
        problem = self.confirm(self.manager_client, self.MODULES, proposal, expected=409, password='Invalid-credential-2026')
        self.assertNotContains(problem, 'Invalid-credential-2026', status_code=409)
        self.assertFalse(ClinicModuleActivationRequest.objects.exists())
        self.confirm(self.manager_client, self.MODULES, proposal)
        row = ClinicModuleActivationRequest.objects.get()
        fields = {'request_id': row.pk, 'decision': 'approve'}
        self.assertEqual(row.state, 'PENDING')
        self.assertFalse(ClinicModuleActivation.objects.exists())
        summary = self.manager_client.get(reverse(self.MODULES))
        self.assertNotContains(summary, self.BASIS)
        self.preview(self.manager_client, self.MODULES, 'review', fields, expected=403)
        self.preview(self.other_client, self.MODULES, 'review', fields, expected=404)
        review = self.preview(self.review_client, self.MODULES, 'review', fields)
        self.confirm(self.review_client, self.MODULES, review)
        self.confirm(self.review_client, self.MODULES, review)
        row.refresh_from_db()
        self.assertEqual((row.state, row.reviewed_by_id), ('APPROVED', self.reviewer.pk))
        self.assertEqual(ClinicModuleActivation.objects.get().operating_revision, 1)
        audit = AuditEvent.objects.get(event_type='CLINIC_MODULE_REVIEWED', subject_key=str(row.pk))
        self.assertNotIn(self.BASIS, audit.reason)
        self.assertNotIn(self.BASIS, str(audit.change_summary))

    def test_old_activation_preview_cannot_restore_an_aba_state(self):
        old = self.preview(self.manager_client, self.MODULES, 'request', self.module_request('PRODUCTION'))
        self.set_module('PRODUCTION')
        self.set_module('DISABLED')
        self.confirm(self.manager_client, self.MODULES, old, expected=409)
        current = ClinicModuleActivation.objects.get(clinic=self.a, module_code='PRESCRIPTION')
        self.assertEqual((current.operating_mode, current.operating_revision), ('DISABLED', 2))
        self.assertEqual(ClinicModuleActivationRequest.objects.count(), 2)

    def test_examination_toggle_retains_history_and_rejects_foreign_and_aba(self):
        local, foreign = self.project(self.a), self.project(self.b)
        duty = ExaminationDuty.objects.create(project=local, user=self.reviewer, kind='REVIEW')
        self.assertNotContains(self.manager_client.get(reverse(self.EXAM)), foreign.name)
        self.preview(self.manager_client, self.EXAM, 'project', {'project': foreign.pk, 'action': 'DISABLE'}, expected=404)
        fields = {'project': local.pk, 'action': 'DISABLE'}
        old = self.preview(self.manager_client, self.EXAM, 'project', fields)
        local.refresh_from_db()
        self.assertEqual(local.operating_mode, 'SITE')
        self.change(self.EXAM, 'project', fields)
        local.refresh_from_db()
        duty.refresh_from_db()
        self.assertEqual((local.operating_mode, local.operating_revision, duty.is_active), ('SUSPENDED', 2, False))
        self.change(self.EXAM, 'project', dict(fields, action='ENABLE'))
        self.confirm(self.manager_client, self.EXAM, old, expected=409)
        local.refresh_from_db()
        duty.refresh_from_db()
        foreign.refresh_from_db()
        self.assertEqual((local.operating_mode, local.operating_revision, duty.is_active), ('SITE', 3, False))
        self.assertEqual((foreign.operating_mode, foreign.operating_revision), ('SITE', 1))
        self.assertEqual(AuditEvent.objects.filter(event_type='CLINIC_MAINTENANCE_CONFIRMED', subject_key=str(local.pk)).count(), 2)

    def test_catalogue_preserves_stock_references_and_rejects_foreign_delete_and_aba(self):
        self.change(self.CATALOGUE, 'ADD_DRUG', self.DRUG)
        self.change(self.CATALOGUE, 'ADD_SUPPLY', self.SUPPLY)
        drug = PrescriptionCatalogueItem.objects.get(clinic=self.a, code=self.DRUG['code'])
        supply = StockItem.objects.get(clinic=self.a, code=self.SUPPLY['code'])
        lot = StockLot.objects.create(item=drug.stock_item, code='FORM-LOT', expires_on=self.now.date() + timedelta(days=30))
        other = StockItem.objects.create(clinic=self.b, code='FORM-OUT', name='外店目录行', unit='件', kind='MATERIAL')
        self.assertNotContains(self.manager_client.get(reverse(self.CATALOGUE)), other.name)
        self.preview(self.manager_client, self.CATALOGUE, 'status', {'item': other.pk, 'action': 'DISABLE_SUPPLY'}, expected=404)
        self.preview(self.manager_client, self.CATALOGUE, 'status', {'item': drug.pk, 'action': 'DELETE_DRUG'}, expected=400)
        self.preview(self.manager_client, self.CATALOGUE, 'ADD_DRUG', dict(self.DRUG, name='未经确认的覆盖'), expected=400)
        self.preview(self.manager_client, self.CATALOGUE, 'ADD_DRUG', dict(self.DRUG, code='FORM-DEMO-99'), expected=400)
        drug_toggle = self.preview(self.manager_client, self.CATALOGUE, 'status', {'item': drug.pk, 'action': 'DISABLE_DRUG'})
        self.confirm(self.manager_client, self.CATALOGUE, drug_toggle, name='替换原商品名', strength='替换原规格', action='DELETE_DRUG')
        drug.refresh_from_db()
        lot.refresh_from_db()
        self.assertEqual((drug.name, drug.strength, drug.is_active, lot.item_id),
                         (self.DRUG['name'], self.DRUG['strength'], False, drug.stock_item.pk))
        self.change(self.CATALOGUE, 'status', {'item': drug.pk, 'action': 'ENABLE_DRUG'})
        drug.refresh_from_db()
        self.assertTrue(drug.is_active)

        fields = {'item': supply.pk, 'action': 'DISABLE_SUPPLY'}
        old = self.preview(self.manager_client, self.CATALOGUE, 'status', fields)
        self.change(self.CATALOGUE, 'status', fields)
        self.assertFalse(available_items(StockItem.objects.filter(pk=supply.pk)).exists())
        self.change(self.CATALOGUE, 'status', dict(fields, action='ENABLE_SUPPLY'))
        self.confirm(self.manager_client, self.CATALOGUE, old, expected=409)
        availability = StockItemAvailability.objects.get(item=supply)
        self.assertEqual((availability.is_active, availability.revision), (True, 2))
        self.assertFalse(StockItemAvailability.objects.filter(item=other).exists())
        with self.assertRaises(IntegrityError), transaction.atomic():
            StockItemAvailability.objects.filter(pk=availability.pk).update(revision=1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            availability.delete()

    def test_duties_use_formal_scope_expire_and_reject_foreign_and_aba(self):
        local, foreign = self.project(self.a), self.project(self.b)
        doctor = self.user('web-doctor', 'DENTIST', dentist=Dentist.objects.create(
            employee_no='WEB-EMP', name='核验医师岗位', date_of_birth=date(1980, 1, 1), home_address='隔离地址',
            phone='000000', email='web-dentist@example.test',
        ))
        pharma = self.user('web-pharmacist', 'PHARMACIST', self.a)
        nurse = self.user('web-nurse', 'NURSE', self.a)
        other = self.user('web-away-pharmacist', 'PHARMACIST', self.b)
        prior, until = self.now - timedelta(days=2), self.now + timedelta(days=3)
        ProfessionalAuthorization.objects.create(user=doctor, clinic=self.a, source_kind='DOCUMENT',
            source_reference='WEB-SCOPE-REF', issuer='隔离核验机关', credential_from=prior, credential_until=until,
            valid_from=prior, valid_until=until, can_read=True, can_record=True, state='APPROVED', created_by=self.manager)
        ClinicalReviewerAppointment.objects.create(user=doctor, clinic=self.a, reference='WEB-ROLE-REF',
                                                    valid_from=prior, valid_until=until, appointed_by=self.reviewer)
        self.preview(self.manager_client, self.DUTIES, 'GRANT', self.term(other, 'REVIEW'), expected=404)
        self.preview(self.manager_client, self.DUTIES, 'GRANT', self.term(doctor, 'EXAM_REVIEW', foreign), expected=404)
        self.preview(self.manager_client, self.DUTIES, 'GRANT', self.term(self.manager, 'REVIEW'), expected=403)
        self.preview(self.manager_client, self.DUTIES, 'GRANT', self.term(doctor, 'EXAM_REVIEW', local), expected=404)
        ProfessionalAuthorization.objects.create(user=doctor, clinic=self.a, service=local.service, source_kind='DOCUMENT',
            source_reference='WEB-EXAM-SCOPE', issuer='隔离核验机关', credential_from=prior, credential_until=until,
            valid_from=prior, valid_until=until, can_read=True, state='APPROVED', created_by=self.manager)
        for actor, kind, project in ((doctor, 'PRESCRIBE', None), (pharma, 'REVIEW', None), (pharma, 'DISPENSE', None),
                                     (nurse, 'EXECUTE', None), (nurse, 'STERILITY', None), (doctor, 'EXAM_REVIEW', local)):
            with self.subTest(kind=kind):
                self.change(self.DUTIES, 'GRANT', self.term(actor, kind, project))
        self.assertTrue(active_duties(doctor.pk, 'PRESCRIBE').exists())
        self.assertTrue(active_duties(pharma.pk, 'REVIEW').exists())
        self.assertTrue(active_duties(pharma.pk, 'DISPENSE').exists())
        self.assertEqual(active_nursing_duties(nurse.pk).count(), 2)
        exam_duty = ExaminationDuty.objects.get(user=doctor, project=local, kind='REVIEW')
        self.assertTrue(current_duties().filter(pk=exam_duty.pk).exists())
        with patch('django.utils.timezone.now', return_value=self.now + timedelta(days=1, seconds=1)):
            self.assertFalse(active_duties(doctor.pk, 'PRESCRIBE').exists())
            self.assertFalse(active_duties(pharma.pk, 'REVIEW').exists())
            self.assertFalse(active_duties(pharma.pk, 'DISPENSE').exists())
            self.assertFalse(active_nursing_duties(nurse.pk).exists())
            self.assertFalse(current_duties().filter(pk=exam_duty.pk).exists())
        self.change(self.DUTIES, 'REVOKE', {'kind': 'DISPENSE', 'staff': pharma.pk})
        self.assertIsNotNone(PrescriptionDuty.objects.get(user=pharma, kind='DISPENSE').revoked_at)
        self.assertFalse(active_duties(pharma.pk, 'DISPENSE').exists())
        self.change(self.DUTIES, 'REVOKE', {'kind': 'STERILITY', 'staff': nurse.pk})
        self.assertIsNotNone(NursingDuty.objects.get(user=nurse, kind='STERILITY').revoked_at)
        fields = {'kind': 'EXAM_REVIEW', 'staff': doctor.pk, 'project': local.pk}
        old = self.preview(self.manager_client, self.DUTIES, 'REVOKE', fields)
        self.change(self.DUTIES, 'REVOKE', fields)
        self.assertFalse(current_duties().filter(pk=exam_duty.pk).exists())
        self.change(self.DUTIES, 'GRANT', self.term(doctor, 'EXAM_REVIEW', local))
        self.confirm(self.manager_client, self.DUTIES, old, expected=409)
        self.assertTrue(current_duties().filter(pk=exam_duty.pk).exists())
        self.assertFalse(ExaminationDuty.objects.filter(project=foreign).exists())

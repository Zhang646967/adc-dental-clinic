"""HTTP and real database contracts for the G3 clinic maintenance controls."""
from datetime import timedelta
from urllib.parse import urljoin
from uuid import uuid4

from django.db import connection
from django.test import TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import RoleAssignment, UserAccount
from care.models import AuditEvent
from clinical.examination_models import ExaminationProject
from clinical.prescription_models import PrescriptionCatalogueItem, PrescriptionDuty
from registry.models import ClinicModuleActivation, ClinicModuleActivationRequest
from supplies.models import StockItem
from tests import test_governance_web_admin as fixtures


@override_settings(ADC_CLINICAL_SYNTHETIC=False, ADC_READ_ONLY=False)
class ClinicMaintenanceSelectTests(TransactionTestCase):
    def setUp(self):
        self.assertEqual(connection.vendor, 'postgresql')
        self.local = fixtures.GovernanceWebAdminTests.clinic('G3-LOCAL')
        self.foreign = fixtures.GovernanceWebAdminTests.clinic('G3-FOREIGN')
        self.manager = self.staff('g3-manager', self.local, 'MANAGER')
        self.peer = self.staff('g3-reviewer', self.local, 'MANAGER')
        self.other = self.staff('g3-other-manager', self.foreign, 'MANAGER')
        self.client = fixtures.GovernanceWebAdminTests.browser(self.manager, 'MANAGER', self.local)
        self.peer_client = fixtures.GovernanceWebAdminTests.browser(self.peer, 'MANAGER', self.local)

    def staff(self, username, clinic, role, *, first_name=''):
        account = UserAccount.objects.create_user(username=username, first_name=first_name,
            password=fixtures.GovernanceWebAdminTests.PASSWORD)
        RoleAssignment.objects.create(user=account, clinic=clinic, scope_kind='CLINIC', role=role)
        return account

    @staticmethod
    def choice_ids(response, name):
        return {key for key, _ in response.context['form'].fields[name].widget.choices if key != ''}

    def follow_shortcut(self, client, route, label, key, value):
        base = reverse(route)
        page = client.get(base)
        item = next(record for listing in page.context['tables'] for record in listing['rows']
                    if record['label'] == label and record['prefill'].get(key) == value)
        self.assertContains(page, f'href="{item["href"].replace("&", "&amp;")}"')
        prefilled = client.get(urljoin(base, item['href']))
        self.assertEqual(prefilled.status_code, 200)
        self.assertEqual(prefilled.context['form'][key].value(), value)
        self.assertNotIn('proposal_token', fixtures.HiddenFields(prefilled).values)
        return prefilled

    def test_independent_request_shortcut_prefills_without_decision_or_write(self):
        pending = ClinicModuleActivationRequest.objects.create(clinic=self.local, module_code='PRESCRIPTION',
            operating_mode='PRODUCTION', based_on_revision=0, requested_by=self.manager,
            reason='本店申请核对依据', operation_id=uuid4())
        foreign = ClinicModuleActivationRequest.objects.create(clinic=self.foreign, module_code='DISPENSING',
            operating_mode='PRODUCTION', based_on_revision=0, requested_by=self.other,
            reason='他店申请核对依据', operation_id=uuid4())
        route = 'clinic_module_admin'
        original_audits = AuditEvent.objects.count()
        prefilled = self.follow_shortcut(self.peer_client, route, '去复核', 'request_id', pending.pk)
        self.assertContains(prefilled, '<select name="request_id"')
        self.assertEqual(self.choice_ids(prefilled, 'request_id'), {pending.pk})
        self.assertIsNone(prefilled.context['form']['decision'].value())
        self.assertNotContains(prefilled, '他店申请核对依据')
        for client, target in ((self.client, pending.pk), (self.peer_client, foreign.pk)):
            page = client.get(reverse(route), {'flow': 'review', 'request_id': target, 'decision': 'approve'})
            self.assertIsNone(page.context['form']['request_id'].value())
            self.assertIsNone(page.context['form']['decision'].value())
            self.assertNotContains(page, f'?flow=review&amp;request_id={target}"')
        self.assertEqual(AuditEvent.objects.count(), original_audits)
        self.assertFalse(ClinicModuleActivation.objects.exists())
        pending.refresh_from_db()
        self.assertEqual(pending.state, 'PENDING')

        page_fields = fixtures.HiddenFields(prefilled).values
        preview = self.peer_client.post(reverse(route), {**page_fields, 'phase': 'preview', 'flow': 'review',
            'request_id': pending.pk, 'decision': 'approve'})
        self.assertContains(preview, 'name="proposal_token"')
        self.assertFalse(ClinicModuleActivation.objects.exists())
        confirmation = {**fixtures.HiddenFields(preview).values, 'confirmed': 'on', 'phase': 'confirm'}
        self.assertEqual(self.peer_client.post(reverse(route), {**confirmation, 'password': 'bad'}).status_code, 409)
        self.assertFalse(ClinicModuleActivation.objects.exists())
        result = self.peer_client.post(reverse(route), {**confirmation,
            'password': fixtures.GovernanceWebAdminTests.PASSWORD})
        self.assertRedirects(result, reverse(route))
        self.assertEqual(ClinicModuleActivation.objects.get().operating_mode, 'PRODUCTION')

    def test_project_and_catalogue_shortcuts_distinguish_local_objects_and_record_types(self):
        local = fixtures.GovernanceWebAdminTests.project(self.local)
        foreign = fixtures.GovernanceWebAdminTests.project(self.foreign)
        inactive = ExaminationProject.objects.create(service=local.service, code='INACTIVE', name='已弃用检查项目',
            operating_mode='SITE', is_active=False)
        material = StockItem.objects.create(clinic=self.local, code='LOCAL-S', kind='IMPLANT', unit='枚', name='本店材料')
        other = StockItem.objects.create(clinic=self.foreign, code='OTHER-S', kind='MATERIAL', unit='盒', name='他店耗材')
        drug = PrescriptionCatalogueItem.objects.create(pk=material.pk, clinic=self.local, code='LOCAL-D',
            name='本店药品', route='ORAL', strength='规格甲', dose_unit='片', quantity_unit='盒')
        original_audits = AuditEvent.objects.count()
        project = self.follow_shortcut(self.client, 'clinic_examination_admin', '暂停', 'project', local.pk)
        self.assertContains(project, '<select name="project"')
        self.assertEqual(self.choice_ids(project, 'project'), {local.pk})
        self.assertNotContains(project, foreign.name)
        self.assertNotContains(project, inactive.name)
        self.assertEqual(project.context['form']['action'].value(), 'DISABLE')
        for action, matching, wrong in [('DISABLE_DRUG', '本店药品 · 规格甲', '本店材料'),
                                         ('DISABLE_SUPPLY', '本店材料 · 枚', '本店药品')]:
            page = self.client.get(reverse('clinic_catalogue_admin'), {'flow': 'status', 'item': material.pk,
                'action': action})
            self.assertContains(page, '<select name="item"')
            self.assertEqual(self.choice_ids(page, 'item'), {material.pk})
            labels = [label for _, label in page.context['form'].fields['item'].widget.choices]
            self.assertTrue(any(matching in label for label in labels))
            self.assertFalse(any(wrong in label for label in labels))
            self.assertEqual(page.context['form']['item'].value(), material.pk)
            self.assertEqual(page.context['form']['action'].value(), action)
            self.assertNotContains(page, other.name)
            self.assertNotIn('proposal_token', fixtures.HiddenFields(page).values)
        with override_settings(ADC_READ_ONLY=True):
            self.assertNotContains(self.client.get(reverse('clinic_examination_admin')), f'project={local.pk}')
        self.assertEqual(AuditEvent.objects.count(), original_audits)
        local.refresh_from_db()
        drug.refresh_from_db()
        self.assertEqual(local.operating_mode, 'SITE')
        self.assertTrue(drug.is_active)

    def test_duty_shortcut_and_select_exclude_other_clinics_and_technical_accounts(self):
        pharmacist = self.staff('g3-local-pharmacy', self.local, 'PHARMACIST', first_name='本店审方人员')
        other = self.staff('g3-other-pharmacy', self.foreign, 'PHARMACIST', first_name='他店审方人员')
        technical = self.staff('g3-technical', self.local, 'PHARMACIST', first_name='系统技术账号')
        RoleAssignment.objects.create(user=technical, scope_kind='TECHNICAL', role='SYSADMIN')
        now = timezone.now()
        for account, clinic in ((pharmacist, self.local), (other, self.foreign), (technical, self.local)):
            PrescriptionDuty.objects.create(user=account, clinic=clinic, kind='REVIEW', reference='SYNTHETIC-G3',
                valid_from=now - timedelta(days=1), valid_until=now + timedelta(days=1))
        route = 'clinic_duties_admin'
        grant = self.client.get(reverse(route), {'flow': 'GRANT'})
        self.assertContains(grant, '<select name="staff"')
        self.assertContains(grant, '本店审方人员 · 药师')
        self.assertEqual(self.choice_ids(grant, 'staff'), {pharmacist.pk})
        self.assertNotContains(grant, '他店审方人员')
        self.assertNotContains(grant, '系统技术账号')
        page = self.follow_shortcut(self.client, route, '提前撤回', 'staff', pharmacist.pk)
        self.assertEqual(page.context['form']['kind'].value(), 'REVIEW')
        self.assertEqual(self.choice_ids(page, 'staff'), {pharmacist.pk})
        forged = self.client.get(reverse(route), {'flow': 'REVOKE', 'staff': pharmacist.pk, 'kind': 'DISPENSE'})
        self.assertIsNone(forged.context['form']['staff'].value())
        self.assertEqual(PrescriptionDuty.objects.filter(revoked_at__isnull=True).count(), 3)

from django.test import TransactionTestCase, override_settings
from django.urls import reverse

from registry.models import ClinicModuleActivationRequest
from registry.module_activation_models import OperatingMode
from tests.test_clinic_module_activation import ApprovalFixture
from tests.test_clinical_authority import AuthorityFixture
from tests.workspace_client import WorkspaceClient


@override_settings(ADC_CLINICAL_SYNTHETIC=False)
class MaintenancePreviewGuiTests(ApprovalFixture, AuthorityFixture, TransactionTestCase):
    def setUp(self):
        self.setup_authority()
        self.operator = self.add_activation_reviewer()
        self.route = reverse('clinic_module_admin')

    def test_request_shows_effective_and_requested_status_before_any_write(self):
        client = WorkspaceClient()
        client.force_login(self.manager)
        entry = client.get(self.route, {'flow': 'request'})
        self.assertContains(entry, '1. 填写资料')
        self.assertContains(entry, 'form-grid-2')

        preview = client.post(self.route, {
            'phase': 'preview', 'flow': 'request', 'module_code': 'PRESCRIPTION',
            'operating_mode': OperatingMode.PRODUCTION, 'reason': '验收门店启用依据',
        })
        self.assertContains(preview, '独立复核通过后')
        self.assertContains(preview, 'aria-current="step">2. 核对变更')
        self.assertContains(preview, 'name="proposal_token"')
        self.assertEqual(preview.context['change']['before'], OperatingMode.DISABLED.label)
        self.assertEqual(preview.context['change']['after'], OperatingMode.PRODUCTION.label)
        self.assertFalse(ClinicModuleActivationRequest.objects.exists())

        result = client.post(self.route, {
            'phase': 'confirm', 'flow': 'request', 'password': 'test-only-pass-789',
            'confirmed': 'on', 'proposal_token': preview.context['confirm']['proposal_token'].value(),
        }, follow=True)
        self.assertContains(result, '办理完成，已保留本次记录。')
        self.assertEqual(ClinicModuleActivationRequest.objects.get().state, 'PENDING')

    def test_rejection_displays_the_preserved_value_and_keeps_preview_read_only(self):
        pending = self.request_module('PRESCRIPTION')
        client = WorkspaceClient()
        client.force_login(self.operator)
        preview = client.post(self.route, {
            'phase': 'preview', 'flow': 'review', 'request_id': pending.pk, 'decision': 'reject',
        })
        self.assertContains(preview, '原申请目标')
        self.assertContains(preview, '驳回')
        self.assertEqual(preview.context['change']['before'], preview.context['change']['after'])
        pending.refresh_from_db()
        self.assertEqual(pending.state, 'PENDING')

"""PostgreSQL and HTTP acceptance for scoped management radar counts."""
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.db import DatabaseError, connection
from django.test import TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from accounts.models import RoleAssignment, UserAccount
from adc_core.rules import BUSINESS_TZ
from clinical.archive_models import ClinicalArchive
from clinical.encounter_models import ClinicalEncounter
from clinical.prescription_models import PrescriptionCatalogueItem, PrescriptionDuty
from coordination.models import CoordinationTask
from finance.daily_facts import day_facts
from finance.daily_models import DailyClose
from registry.module_activation_models import ClinicModuleActivation, ClinicModuleActivationRequest
from scheduling.worklists import day_bounds
from supplies.models import NursingDuty, SterileHold, SterilePack, StockItem, StockLot, StockMovement
from tests.test_business_worklists import BusinessFixture
from tests.workspace_client import WorkspaceClient
from workspaces.context import SESSION_KEY
from workspaces.models import WorkspaceContext
from workspaces.radar import morning_radar


@override_settings(ADC_CLINICAL_SYNTHETIC=True, ADC_STOCK_REHEARSAL=True, ADC_PRESCRIPTION_REHEARSAL=True,
                   ADC_DISPENSING_REHEARSAL=True)
class MorningRadarTests(BusinessFixture, TransactionTestCase):
    def setUp(self):
        self.setup_business()
        self.today = timezone.now().astimezone(BUSINESS_TZ).date()
        start, _ = day_bounds(self.today)
        self.now = start + timedelta(hours=11)
        RoleAssignment.objects.create(user=self.manager, role='MANAGER', scope_kind='CLINIC', clinic=self.b)
        self.nurse = UserAccount.objects.create_user(username='radar_nursing')
        self.pharmacist = UserAccount.objects.create_user(username='radar_pharmacy')
        for clinic in (self.a, self.b):
            RoleAssignment.objects.create(user=self.nurse, role='NURSE', scope_kind='CLINIC', clinic=clinic)
        RoleAssignment.objects.create(user=self.pharmacist, role='PHARMACIST', scope_kind='CLINIC', clinic=self.a)
        PrescriptionDuty.objects.create(user=self.pharmacist, clinic=self.a, kind='DISPENSE',
                                        valid_from=self.now - timedelta(days=1), valid_until=self.now + timedelta(days=1))


    def _client(self, user):
        client = WorkspaceClient()
        client.force_login(user)
        return client

    def _home(self, client, role):
        with patch('workspaces.radar.timezone.now', return_value=self.now):
            return client.get(reverse(role.lower() + '_home'))

    def _cards(self, response):
        self.assertEqual(response.status_code, 200)
        return {item['key']: item for item in response.context['morning_radar']}

    def _lot(self, clinic, code, day, *, kind=StockItem.Kind.MATERIAL, quantity=1):
        rx = None
        if kind == StockItem.Kind.DRUG:
            rx = PrescriptionCatalogueItem.objects.create(
                clinic=clinic, code=code, name='待核对药品', strength='10 mg', dose_unit='mg',
                quantity_unit='盒', route='ORAL',
            )
        item = StockItem.objects.create(clinic=clinic, kind=kind, code=code, name='待核对库存',
                                        unit=rx.quantity_unit if rx else '件', prescription_item=rx)
        lot = StockLot.objects.create(item=item, code=code, expires_on=day)
        if quantity:
            actor = self.pharmacist if kind == StockItem.Kind.DRUG else self.manager
            StockMovement.objects.create(lot=lot, kind='RECEIPT', actor=actor, quantity=quantity,
                                         reference=code, reason='本轮隔离验收', operation_id=uuid4())
        return lot

    def _pack(self, clinic, code, when):
        duty, _ = NursingDuty.objects.get_or_create(
            user=self.nurse, clinic=clinic, kind='STERILITY', defaults={
                'valid_from': self.now - timedelta(days=1), 'valid_until': self.now + timedelta(days=30),
                'reference': '已登记检测职责',
            },
        )
        with patch('django.utils.timezone.now', return_value=self.now - timedelta(hours=4)):
            return SterilePack.objects.create(
                clinic=clinic, code=code, valid_until=when, released_by=self.nurse, duty=duty,
                process_reference='已登记检测凭据', processed_at=self.now - timedelta(hours=5), operation_id=uuid4(),
            )

    def _work(self, clinic, source, visit, *, self_requested=False):
        ClinicModuleActivationRequest.objects.create(
            clinic=clinic, module_code='PRESCRIPTION', operating_mode='DISABLED', based_on_revision=0,
            requested_by=self.manager if self_requested else self.front, reason='隔离验收申请依据', operation_id=uuid4(),
        )
        facts = day_facts(clinic.pk, self.today)
        DailyClose.objects.create(
            clinic=clinic, business_date=self.today, version=1, snapshot=facts,
            declared=facts['totals'], evidence='隔离验收凭据',
            reason='隔离验收原因', prepared_by=self.manager, operation_id=uuid4(),
        )
        CoordinationTask.objects.create(slot=source, purpose='REPLACE', opening_reason='PLAN_CHANGE',
                                        created_by=self.manager, due_at=self.now - timedelta(hours=1),
                                        creation_operation=uuid4())
        encounter = ClinicalEncounter.objects.get(visit=visit)
        return ClinicalArchive.objects.create(encounter=encounter, responsible=self.front,
                                              due_at=self.now - timedelta(hours=2))

    def test_manager_scopes_every_count_and_keeps_only_authorized_links(self):
        arrived = self.visit_at(self.now - timedelta(hours=1), status='CHECKED_IN')
        started = self.visit_at(self.now - timedelta(minutes=30), status='CHECKED_IN')
        ClinicalEncounter.objects.create(visit=started, opened_by=self.front)
        self.visit_at(self.now + timedelta(hours=1))
        self.visit_at(self.now + timedelta(days=1) + timedelta(hours=1))
        peer = self.visit_at(self.now - timedelta(minutes=30), clinic=self.b, dentist=self.d2, patient=self.p2,
                             status='CHECKED_IN')
        ClinicalEncounter.objects.create(visit=peer, opened_by=self.front)
        self._work(self.a, started.availability_slot, started)
        self._work(self.b, peer.availability_slot, peer, self_requested=True)
        ClinicModuleActivationRequest.objects.create(
            clinic=self.a, module_code='DISPENSING', operating_mode='DISABLED', based_on_revision=0,
            requested_by=self.manager, reason='本人申请不计独立复核', operation_id=uuid4(),
        )
        self._lot(self.a, 'private-lot-a', self.today)
        self._lot(self.b, 'private-lot-b', self.today, kind=StockItem.Kind.IMPLANT)
        self._lot(self.a, 'private-lot-drug', self.today + timedelta(days=7), kind=StockItem.Kind.DRUG)
        self._lot(self.a, 'private-lot-far', self.today + timedelta(days=8))
        self._lot(self.a, 'private-lot-empty', self.today, quantity=0)
        self._pack(self.a, 'private-sterile-a', self.now + timedelta(days=7))
        pack = self._pack(self.a, 'private-sterile-held', self.now + timedelta(days=1))
        SterileHold.objects.create(pack=pack, actor=self.nurse, duty=pack.duty, reason='隔离样本', operation_id=uuid4())
        self._pack(self.b, 'private-sterile-b', self.now + timedelta(days=1))

        client = self._client(self.manager)
        response = self._home(client, 'MANAGER')
        cards = self._cards(response)
        self.assertContains(response, '今日门店运行与风控速览')
        self.assertEqual({key: item['count'] for key, item in cards.items()}, {
            'appointments': 3, 'arrivals': 1, 'waiting': 1, 'materials': 1, 'drugs': 1, 'sterile': 1,
            'module_reviews': 1, 'daily_close': 1, 'coordination': 1, 'archives': 1,
        })
        self.assertEqual(cards['appointments']['link'], reverse('visits', query={'queue': 'today'}))
        self.assertEqual(cards['materials']['link'], reverse('stock_queue'))
        self.assertFalse(cards['drugs']['link'])
        self.assertFalse(cards['sterile']['link'])
        for item in cards.values():
            if item['link']:
                self.assertEqual(client.get(item['link']).status_code, 200, item['link'])
        for secret in [self.p1.name, self.p2.name, self.p1.patient_no, self.p2.patient_no, arrived.visit_no,
                       'private-lot-a', 'private-sterile-a', '隔离验收凭据']:
            self.assertNotContains(response, secret)

        self.assertEqual(client.post(reverse('activate_clinic'), {'clinic': self.b.pk}).status_code, 302)
        switched = self._cards(self._home(client, 'MANAGER'))
        self.assertEqual((switched['appointments']['count'], switched['waiting']['count'],
                          switched['module_reviews']['count']), (1, 0, 0))

    def test_hq_only_aggregate_and_supply_activation_is_per_clinic(self):
        self.visit_at(self.now + timedelta(hours=1))
        peer = self.visit_at(self.now + timedelta(hours=2), clinic=self.b, dentist=self.d2, patient=self.p2)
        self._lot(self.a, 'permitted-lot', self.today)
        self._lot(self.b, 'disabled-lot', self.today)
        self._pack(self.b, 'disabled-pack', self.now + timedelta(days=1))
        ClinicModuleActivation.objects.create(
            clinic=self.b, module_code='SUPPLIES_NURSING', operating_mode='DISABLED',
            requested_by=self.manager, reviewed_by=self.front, reason='隔离验收停用模块', operation_id=uuid4(),
        )

        client = self._client(self.hq)
        response = self._home(client, 'HQ')
        self.assertContains(response, '连锁风控与缺项速览')
        cards = self._cards(response)
        self.assertEqual((cards['appointments']['count'], cards['materials']['count'], cards['sterile']['count']), (2, 1, 0))
        self.assertTrue(all(not item['link'] for item in cards.values()))
        for private in (self.p1.name, self.p2.name, peer.visit_no, 'permitted-lot', 'disabled-lot', 'disabled-pack'):
            self.assertNotContains(response, private)

        manager = self._client(self.manager)
        self.assertEqual(manager.post(reverse('activate_clinic'), {'clinic': self.b.pk}).status_code, 302)
        disabled = self._cards(self._home(manager, 'MANAGER'))
        self.assertTrue({'drugs', 'materials', 'sterile'}.isdisjoint(disabled))

    def test_permissions_stale_context_and_read_only_database_behavior(self):
        manager = self._client(self.manager)
        ctx = WorkspaceContext.objects.get(pk=manager.session[SESSION_KEY])
        self.manager._adc_workspace = ctx
        with override_settings(ADC_READ_ONLY=True), CaptureQueriesContext(connection) as queries:
            self.assertTrue(morning_radar(self.manager, ctx))
        self.assertFalse(any(q['sql'].lstrip().upper().startswith(('INSERT', 'UPDATE', 'DELETE'))
                             for q in queries.captured_queries))
        with override_settings(ADC_READ_ONLY=True):
            response = self._home(manager, 'MANAGER')
        self.assertContains(response, '今日门店运行与风控速览')
        with patch('workspaces.radar._metrics', side_effect=DatabaseError('SUPPRESSED DIAGNOSTIC')):
            response = self._home(manager, 'MANAGER')
        self.assertNotContains(response, 'data-morning-radar')
        self.assertNotContains(response, 'SUPPRESSED DIAGNOSTIC')
        WorkspaceContext.objects.filter(pk=ctx.pk).update(revision=ctx.revision + 1)
        self.assertEqual(morning_radar(self.manager, ctx), [])
        self.assertEqual(self._client(self.front).get(reverse('manager_home')).status_code, 403)
        self.assertEqual(self._client(self.front).get(reverse('hq_home')).status_code, 403)

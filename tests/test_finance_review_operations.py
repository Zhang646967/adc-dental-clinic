"""PostgreSQL decision receipts for three independent finance reviews."""
from dataclasses import dataclass
from functools import partial
from typing import Callable

from django.core import signing
from django.db import models
from django.test import TransactionTestCase
from django.utils import timezone

from adc_core.rules import RuleError
from care.models import AuditEvent
from finance import cash_services, daily_services, reconciliation_services
from finance.daily_facts import day_facts
from tests.test_financial_evidence import EvidenceFixture


@dataclass
class Review:
    row: models.Model
    prepare: Callable
    confirm: Callable
    contract: str
    state: str
    audit_type: str
    state_changed: str


class FinanceReviewOperationsTests(EvidenceFixture, TransactionTestCase):
    reason = '独立核对本次凭据'

    def setUp(self):
        self.setup_evidence()

    def cash_review(self):
        _, bill = self.billed()
        row = self.cash(bill)
        return Review(
            row,
            partial(cash_services.prepare_review, actor=self.fin, entry_id=row.pk, decision='approve'),
            partial(cash_services.confirm_cash_review, expected_entry_id=row.pk, confirmed=True),
            cash_services.REVIEW, 'POSTED', 'CASH_POSTED', '该条目已有其他审核结果。',
        )

    def match_review_case(self):
        row = self.proposed(self.posted(), self.imported())
        return Review(
            row,
            partial(reconciliation_services.prepare_match_review, actor=self.fin, match_id=row.pk, decision='approve'),
            partial(reconciliation_services.confirm_match_review, expected_match_id=row.pk, confirmed=True),
            reconciliation_services.REVIEW, 'CONFIRMED', 'RECONCILIATION_REVIEWED', '匹配状态已变化，请核对当前结果。',
        )

    def daily_review(self):
        preview = daily_services.prepare_close(
            actor=self.manager, business_date=self.today, declared=day_facts(self.a.pk, self.today)['totals'],
            evidence='四类凭据已核对', reason='营业日凭据交接',
        )
        row, _ = daily_services.confirm_close(actor=self.manager, proposal_token=preview['proposal_token'], confirmed=True)
        return Review(
            row,
            partial(daily_services.prepare_close_review, actor=self.fin, close_id=row.pk, decision='approve'),
            partial(daily_services.confirm_close_review, expected_close_id=row.pk, confirmed=True),
            daily_services.REVIEW, 'APPROVED', 'DAILY_CLOSE_REVIEWED', '该版本已有其他复核结果。',
        )

    def review_event_count(self, case):
        return AuditEvent.objects.filter(
            event_type=case.audit_type, subject_type=case.row._meta.model_name, subject_key=str(case.row.pk),
        ).count()

    def assert_same_proposal_replays(self, case):
        padded = f' \t{self.reason}\n '
        preview = case.prepare(reason=padded)
        payload = signing.loads(preview['proposal_token'], salt=case.contract)
        self.assertEqual(payload['data']['reason'], self.reason)
        # Preserve the signed ID and leave padding in the signed reason to test
        # confirmation-side normalization, independently of the preview form.
        payload['data']['reason'] = padded
        token = signing.dumps(payload, salt=case.contract, compress=True)
        first, replayed = case.confirm(actor=self.fin, proposal_token=token)
        self.assertFalse(replayed)
        second, replayed = case.confirm(actor=self.fin, proposal_token=token)
        self.assertTrue(replayed)
        case.row.refresh_from_db()
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(second.reviewed_at, first.reviewed_at)
        self.assertEqual(case.row.state, case.state)
        self.assertEqual(case.row.reviewed_by_id, self.fin.pk)
        self.assertEqual(case.row.review_reason, self.reason)
        self.assertEqual(case.row.review_operation_id, payload['operation'])
        self.assertEqual(self.review_event_count(case), 1)

    def assert_different_proposal_rejected(self, case):
        first_token = case.prepare(reason=self.reason)['proposal_token']
        other_token = case.prepare(reason=self.reason)['proposal_token']
        first_payload = signing.loads(first_token, salt=case.contract)
        other_payload = signing.loads(other_token, salt=case.contract)
        self.assertNotEqual(first_payload['operation'], other_payload['operation'])
        self.assertEqual(first_payload['data'], other_payload['data'])
        case.confirm(actor=self.fin, proposal_token=first_token)
        with self.assertRaisesMessage(RuleError, case.state_changed):
            case.confirm(actor=self.fin, proposal_token=other_token)
        case.row.refresh_from_db()
        self.assertEqual(case.row.review_operation_id, first_payload['operation'])
        self.assertEqual(self.review_event_count(case), 1)

    def assert_concurrent_proposal_posts_once(self, case):
        token = case.prepare(reason=self.reason)['proposal_token']
        results = self.race(lambda _: case.confirm(actor=self.actor_copy(self.fin), proposal_token=token))
        self.assertEqual(sorted(replayed for _, replayed in results), [False, True])
        self.assertEqual({row.pk for row, _ in results}, {case.row.pk})
        self.assertEqual(self.review_event_count(case), 1)

    def test_cash_same_proposal_replays_with_normalized_reason(self):
        self.assert_same_proposal_replays(self.cash_review())

    def test_cash_different_proposal_same_reason_is_rejected(self):
        self.assert_different_proposal_rejected(self.cash_review())

    def test_cash_concurrent_same_proposal_posts_one_audit(self):
        self.assert_concurrent_proposal_posts_once(self.cash_review())

    def test_match_same_proposal_replays_with_normalized_reason(self):
        self.assert_same_proposal_replays(self.match_review_case())

    def test_match_different_proposal_same_reason_is_rejected(self):
        self.assert_different_proposal_rejected(self.match_review_case())

    def test_match_concurrent_same_proposal_posts_one_audit(self):
        self.assert_concurrent_proposal_posts_once(self.match_review_case())

    def test_daily_same_proposal_replays_with_normalized_reason(self):
        self.assert_same_proposal_replays(self.daily_review())

    def test_daily_different_proposal_same_reason_is_rejected(self):
        self.assert_different_proposal_rejected(self.daily_review())

    def test_daily_concurrent_same_proposal_posts_one_audit(self):
        self.assert_concurrent_proposal_posts_once(self.daily_review())

    def test_approved_history_without_an_operation_cannot_replay(self):
        case = self.daily_review()
        token = case.prepare(reason=self.reason)['proposal_token']
        # A pre-upgrade terminal row has matching review facts and no receipt ID.
        type(case.row).objects.filter(pk=case.row.pk).update(
            state='APPROVED', lock_version=1, reviewed_by=self.fin,
            reviewed_at=timezone.now(), review_reason=self.reason,
        )
        with self.assertRaisesMessage(RuleError, case.state_changed):
            case.confirm(actor=self.fin, proposal_token=token)
        case.row.refresh_from_db()
        self.assertIsNone(case.row.review_operation_id)
        self.assertEqual(self.review_event_count(case), 0)

    def test_stale_match_retains_operation_but_cannot_replay(self):
        case = self.match_review_case()
        token = case.prepare(reason=self.reason)['proposal_token']
        confirmed, _ = case.confirm(actor=self.fin, proposal_token=token)
        self.evidence_review(self.amendment(confirmed.cash_entry))
        case.row.refresh_from_db()
        self.assertEqual(case.row.state, 'STALE')
        self.assertEqual(case.row.review_operation_id, confirmed.review_operation_id)
        with self.assertRaisesMessage(RuleError, case.state_changed):
            case.confirm(actor=self.fin, proposal_token=token)
        self.assertEqual(self.review_event_count(case), 1)

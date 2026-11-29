from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
import time
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from django.core.cache import cache
from django.db import connection, connections
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from accounts import auth_providers
from adc_core.cache_leases import current_lease, refresh_lease
from adc_core.models import CacheRefreshLease, SharedCacheEntry
from adc_core.rules import RuleError


@override_settings(
    ADC_PATIENT_AUTH_MODE='live',
    ADC_PATIENT_IDENTITY_PROVIDER='disabled',
    ADC_WECHAT_MINI_APP_ID='wx' + '1' * 16,
    ADC_WECHAT_MINI_APP_SECRET='isolated-provider-placeholder',
    ADC_WECHAT_PHONE_ENABLED=True,
)
class SharedCacheTests(TransactionTestCase):
    def test_database_cache_cross_connection_and_expiry(self):
        cache.set('isolated-probe', 'stored', 60)
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_backend_pid()')
            initial = cursor.fetchone()[0]

        def read():
            try:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_backend_pid()')
                    pid = cursor.fetchone()[0]
                return pid, cache.get('isolated-probe')
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=1) as pool:
            pid, value = pool.submit(read).result(10)
            self.assertNotEqual(pid, initial)
            self.assertEqual(value, 'stored')
            SharedCacheEntry.objects.update(expires=timezone.now() - timedelta(seconds=5))
            self.assertIsNone(pool.submit(read).result(10)[1])

    def test_four_concurrent_provider_callers_share_one_fetch_and_ttl(self):
        barrier = Barrier(4, timeout=8)

        def upstream(url, *, data):
            self.assertTrue(connection.get_autocommit())
            self.assertFalse(data['force_refresh'])
            time.sleep(.15)
            return {'access_token': 'isolated-shared-token', 'expires_in': 900}

        def caller():
            try:
                barrier.wait()
                return auth_providers.mini_access_token()
            finally:
                connections.close_all()

        with (patch.object(auth_providers, '_request', side_effect=upstream) as fetch,
              ThreadPoolExecutor(max_workers=4) as pool):
            futures = [pool.submit(caller) for _ in range(4)]
            self.assertEqual([job.result(13) for job in futures], ['isolated-shared-token'] * 4)
        self.assertEqual(fetch.call_count, 1)
        ttl = (SharedCacheEntry.objects.get().expires - timezone.now()).total_seconds()
        self.assertTrue(595 <= ttl <= 600)
        self.assertFalse(CacheRefreshLease.objects.exists())

    def test_phone_reuses_token_and_both_provider_expiry_codes_retry_once(self):
        phone_reply = {'errcode': 0, 'phone_info': {'countryCode': '86', 'purePhoneNumber': '13800000000'}}
        for error in (40001, 42001):
            with self.subTest(error=error):
                cache.clear()
                requests = []

                def upstream(url, *, data, **kwargs):
                    requests.append((url, data))
                    if url.endswith('/stable_token'):
                        token = 'replacement' if data['force_refresh'] else 'original'
                        return {'access_token': token, 'expires_in': 7200}
                    token = parse_qs(urlsplit(url).query)['access_token'][0]
                    return {'errcode': error} if token == 'original' else phone_reply

                with patch.object(auth_providers, '_request', side_effect=upstream):
                    self.assertEqual(auth_providers.mini_access_token(), 'original')
                    self.assertEqual(auth_providers.wechat_phone('synthetic-code'), '13800000000')
                    self.assertEqual(auth_providers.mini_access_token(), 'replacement')
                self.assertEqual(len(requests), 4)
                self.assertFalse(requests[0][1]['force_refresh'])
                self.assertTrue(requests[2][1]['force_refresh'])

    def test_second_provider_rejection_is_not_retried(self):
        results = [
            {'access_token': 'original', 'expires_in': 7200}, {'errcode': 40001},
            {'access_token': 'replacement', 'expires_in': 7200}, {'errcode': 42001},
        ]
        with patch.object(auth_providers, '_request', side_effect=results) as fetch:
            with self.assertRaises(RuleError):
                auth_providers.wechat_phone('synthetic-code')
            self.assertEqual(fetch.call_count, 4)

    def test_expired_lease_can_be_reclaimed_and_old_owner_is_fenced(self):
        key, old = 'a' * 64, uuid4()
        CacheRefreshLease.objects.create(key=key, owner=old, expires=timezone.now() - timedelta(seconds=1))
        with refresh_lease(key) as owner:
            self.assertNotEqual(old, owner)
            with self.assertRaises(RuleError), current_lease(key, old):
                self.fail('Expired owner reached the cache write.')
            with current_lease(key, owner):
                self.assertTrue(CacheRefreshLease.objects.filter(pk=key, owner=owner).exists())
        self.assertFalse(CacheRefreshLease.objects.filter(pk=key).exists())

"""A PostgreSQL lease shared by processes, independent of the cache backend."""
from contextlib import contextmanager
import time
from uuid import uuid4

from django.db import connection, transaction
from django.db.models.functions import Now
from django.views.decorators.debug import sensitive_variables

from adc_core.models import CacheRefreshLease
from adc_core.rules import RuleError


def _try_claim(key, owner):
    # A single autocommit statement arbitrates on the DB clock. No DB lock
    # or business transaction stays open during the provider request.
    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO adc_cache_refresh_lease (key, owner, expires)
            VALUES (%s, %s, statement_timestamp() + interval '45 seconds')
            ON CONFLICT (key) DO UPDATE SET owner = EXCLUDED.owner, expires = EXCLUDED.expires
            WHERE adc_cache_refresh_lease.expires <= statement_timestamp()
            RETURNING 1
        """, [key, owner])
        return cursor.fetchone() is not None


@contextmanager
@sensitive_variables()
def refresh_lease(key):
    if not connection.get_autocommit():
        raise RuleError('服务凭据暂不可刷新，请稍后重试。')
    owner = uuid4()
    deadline = time.monotonic() + 12
    while not _try_claim(key, owner):
        if time.monotonic() >= deadline:
            raise RuleError('服务凭据正在刷新，请稍后重试。')
        time.sleep(0.05)
    try:
        yield owner
    finally:
        CacheRefreshLease.objects.filter(pk=key, owner=owner).delete()


@contextmanager
def current_lease(key, owner):
    """Fence an expired or superseded refresher before changing the cache."""
    with transaction.atomic():
        rental = CacheRefreshLease.objects.select_for_update().filter(pk=key, owner=owner, expires__gt=Now())
        if not rental.exists():
            raise RuleError('服务凭据刷新已超过有效期限，请稍后重试。')
        yield

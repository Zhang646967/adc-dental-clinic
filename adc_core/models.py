from django.db import models


class SharedCacheEntry(models.Model):
    # Column names and types implement Django's DatabaseCache table contract.
    cache_key = models.CharField(max_length=255, primary_key=True)
    value = models.TextField()
    expires = models.DateTimeField(db_index=True)

    class Meta:
        db_table = 'adc_shared_cache'


class CacheRefreshLease(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    owner = models.UUIDField()
    expires = models.DateTimeField(db_index=True)

    class Meta:
        db_table = 'adc_cache_refresh_lease'

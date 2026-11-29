from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name='SharedCacheEntry',
            fields=[
                ('cache_key', models.CharField(max_length=255, primary_key=True, serialize=False)),
                ('value', models.TextField()),
                ('expires', models.DateTimeField(db_index=True)),
            ],
            options={'db_table': 'adc_shared_cache'},
        ),
        migrations.CreateModel(
            name='CacheRefreshLease',
            fields=[
                ('key', models.CharField(max_length=64, primary_key=True, serialize=False)),
                ('owner', models.UUIDField()),
                ('expires', models.DateTimeField(db_index=True)),
            ],
            options={'db_table': 'adc_cache_refresh_lease'},
        ),
    ]

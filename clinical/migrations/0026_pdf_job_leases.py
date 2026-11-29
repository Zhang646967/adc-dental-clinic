from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('clinical', '0025_examination_duty_terms')]

    operations = [
        migrations.CreateModel(
            name='PdfJobLease',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('token', models.UUIDField(unique=True)),
                ('lease_until', models.DateTimeField()),
                ('archive_submission', models.OneToOneField(blank=True, null=True,
                    on_delete=django.db.models.deletion.CASCADE, to='clinical.archivesubmission')),
                ('record_copy_request', models.OneToOneField(blank=True, null=True,
                    on_delete=django.db.models.deletion.CASCADE, to='clinical.recordcopyrequest')),
            ],
            options={
                'db_table': 'adc_pdf_job_lease',
                'constraints': [
                    models.CheckConstraint(
                        condition=models.Q(archive_submission__isnull=False, record_copy_request__isnull=True)
                        | models.Q(archive_submission__isnull=True, record_copy_request__isnull=False),
                        name='pdf_job_lease_exactly_one_source',
                    ),
                ],
            },
        ),
    ]

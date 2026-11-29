"""Ephemeral PDF leases have no effect on retained clinical workflow state."""

from django.db import models
from django.db.models import Q


class PdfJobLease(models.Model):
    archive_submission = models.OneToOneField(
        'clinical.ArchiveSubmission', on_delete=models.CASCADE, null=True, blank=True,
    )
    record_copy_request = models.OneToOneField(
        'clinical.RecordCopyRequest', on_delete=models.CASCADE, null=True, blank=True,
    )
    token = models.UUIDField(unique=True)
    lease_until = models.DateTimeField()

    class Meta:
        db_table = 'adc_pdf_job_lease'
        constraints = [
            models.CheckConstraint(
                condition=Q(archive_submission__isnull=False, record_copy_request__isnull=True)
                | Q(archive_submission__isnull=True, record_copy_request__isnull=False),
                name='pdf_job_lease_exactly_one_source',
            ),
        ]

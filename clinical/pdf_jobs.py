"""Short database-time claims and fenced publication of approved PDF work."""

from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.db.models.functions import Now

from clinical.archive_models import ArchiveSubmission
from clinical.copy_models import RecordCopyRequest
from clinical.pdf_lease_models import PdfJobLease


LEASE_DURATION = timedelta(minutes=15)
JOB_FIELDS = {ArchiveSubmission: 'archive_submission_id', RecordCopyRequest: 'record_copy_request_id'}


@transaction.atomic
def claim(jobs):
    if settings.ADC_READ_ONLY:
        return None
    field = JOB_FIELDS[jobs.model]
    active = PdfJobLease.objects.filter(lease_until__gt=Now())
    eligible = (jobs.filter(state='APPROVED')
                .filter(~Exists(active.filter(**{field: OuterRef('pk')})))
                .order_by('reviewed_at', 'pk').select_for_update(of=('self',), skip_locked=True))
    # PostgreSQL can complete a locked SELECT from a snapshot that predates a
    # lease granted by a transaction which committed before this row was locked.
    # Recheck the lease in a fresh statement before changing it.
    for _ in range(8):
        row = eligible.first()
        if row is None:
            return None
        lookup = {field: row.pk}
        if not active.filter(**lookup).exists():
            token = uuid4()
            PdfJobLease.objects.update_or_create(**lookup, defaults={
                'token': token, 'lease_until': Now() + LEASE_DURATION,
            })
            return row, token
        eligible = eligible.exclude(pk=row.pk)
    return None


def owned_lease(job, token):
    """Call with the business job locked after its ordinary source locks."""
    return (PdfJobLease.objects.select_for_update()
            .filter(**{JOB_FIELDS[type(job)]: job.pk}, token=token, lease_until__gt=Now()).first())


def run_batch(jobs, generate, *, limit, should_stop=None):
    if settings.ADC_READ_ONLY:
        return []
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError('PDF batch size must be between 1 and 100.')
    results = []
    for _ in range(limit):
        if should_stop and should_stop():
            break
        claimed = claim(jobs)
        if claimed is None:
            break
        row, token = claimed
        results.append(generate(row, token))
        jobs = jobs.exclude(pk=row.pk)
    return results

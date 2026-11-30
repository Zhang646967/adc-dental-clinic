"""Read-only operational counts for the active management workspace."""
from datetime import timedelta

from django.db import DatabaseError, transaction
from django.db.models import Count, Exists, OuterRef, Q, Subquery
from django.urls import reverse
from django.utils import timezone

from adc_core.rules import BUSINESS_TZ
from clinical.archive_models import ArchivePackage, ClinicalArchive
from clinical.document_models import ClinicalDocumentVersion
from coordination.models import CoordinationTask
from coordination.task_rules import ACTIVE_STATES
from finance.daily_models import DailyClose
from registry.models import Clinic
from registry.module_activation import module_enabled_clinic_ids
from registry.module_activation_models import ClinicModuleActivationRequest, ModuleCode, ReviewState
from scheduling.models import Visit
from scheduling.worklists import day_bounds, visit_queue, with_record_start
from supplies.models import SterilePack, StockItem
from supplies.stock import lot_choices
from workspaces.context import authorized_clinics, raw_bindings
from workspaces.models import WorkspaceContext


def _overdue_archives(clinics, now):
    packages = ArchivePackage.objects.filter(archive_id=OuterRef('pk'), submission__kind='ARCHIVE')
    latest_document = ClinicalDocumentVersion.objects.filter(
        document__encounter_id=OuterRef('encounter_id'),
    ).order_by('-revision').values('pk')[:1]
    return ClinicalArchive.objects.filter(encounter__visit__clinic_id__in=clinics).alias(
        archived=Exists(packages),
        latest_document=Subquery(latest_document),
        current_archived=Exists(packages.filter(submission__document_version_id=OuterRef('latest_document'))),
    ).filter(
        Q(due_at__lt=now, archived=False) |
        Q(supplement_due_at__lt=now, latest_document__isnull=False, current_archived=False),
    ).count()


def _supply_counts(clinics, now, today):
    supplied = clinics.filter(pk__in=module_enabled_clinic_ids(ModuleCode.SUPPLIES_NURSING))
    if not supplied.exists():
        return {}
    end = now + timedelta(days=7)
    in_stock = lot_choices(StockItem.objects.filter(clinic_id__in=supplied)).filter(
        expires_on__range=(today, today + timedelta(days=7)), recall__isnull=True, available__gt=0,
    )
    materials = in_stock.filter(item__kind__in=(StockItem.Kind.MATERIAL, StockItem.Kind.IMPLANT)).count()
    sterile = SterilePack.objects.filter(
        clinic_id__in=supplied, valid_until__range=(now, end), hold__isnull=True, execution__isnull=True,
    ).count()
    counts = {'materials': materials, 'sterile': sterile}
    dispensing = supplied.filter(pk__in=module_enabled_clinic_ids(ModuleCode.DISPENSING))
    if dispensing.exists():
        counts['drugs'] = in_stock.filter(item__kind=StockItem.Kind.DRUG, item__clinic_id__in=dispensing).count()
    return counts


def _metrics(user, ctx, clinics, now):
    today = now.astimezone(BUSINESS_TZ).date()
    start, end = day_bounds(today)
    visits = Visit.objects.filter(clinic_id__in=clinics)
    booked = visit_queue(visits, 'today', now).aggregate(
        appointments=Count('pk'),
        arrivals=Count('pk', filter=Q(status='SCHEDULED', scheduled_end__gt=now, patient__is_active=True)),
    )
    waiting = with_record_start(visits.filter(
        status='CHECKED_IN', patient__is_active=True, attended_at__gte=start, attended_at__lt=end,
    )).filter(record_started_at__isnull=True).count()

    requests = ClinicModuleActivationRequest.objects.filter(clinic_id__in=clinics, state=ReviewState.PENDING)
    manager = ctx.role == 'MANAGER'
    if manager:
        requests = requests.exclude(requested_by_id=user.pk)

    # A row may offer a destination solely through the current role's existing route policy.
    from workspaces.middleware import route_roles

    def card(key, title, count, route=None, *, query=None):
        link = reverse(route, query=query) if manager and route and ctx.role in route_roles(route, {}) else ''
        return {'key': key, 'title': title, 'count': count, 'link': link}

    cards = [
        card('appointments', '今日预约总数', booked['appointments'], 'visits', query={'queue': 'today'}),
        card('arrivals', '今日待签到', booked['arrivals'], 'visits', query={'queue': 'arrival'}),
        card('waiting', '今日候诊', waiting),
    ]
    supplies = _supply_counts(clinics, now, today)
    if 'drugs' in supplies:
        cards.append(card('drugs', '7 日内临期药品批次', supplies['drugs']))
    if 'materials' in supplies:
        cards.extend([
            card('materials', '7 日内临期耗材批次', supplies['materials'], 'stock_queue'),
            card('sterile', '7 日内临期无菌包', supplies['sterile']),
        ])
    cards.extend([
        card('module_reviews', '启停申请待独立复核', requests.count(), 'clinic_module_admin'),
        card('daily_close', '待核对日结', DailyClose.objects.filter(
            clinic_id__in=clinics, state='PENDING', next_version__isnull=True,
        ).count(), 'daily_close_list', query={'state': 'PENDING'}),
        card('coordination', '逾期待处理协调', CoordinationTask.objects.filter(
            slot__clinic_id__in=clinics, state__in=ACTIVE_STATES, due_at__lt=now,
        ).count(), 'coordination_task_list'),
        card('archives', '逾期待办理归档', _overdue_archives(clinics, now), 'clinical_archive_summary'),
    ])
    return cards


def morning_radar(user, ctx):
    if (not user.is_authenticated or ctx is None or ctx.user_id != user.pk or
            ctx.role not in ('MANAGER', 'HQ') or ctx.login_channel == 'PATIENT'):
        return []
    current = WorkspaceContext.objects.filter(
        pk=ctx.pk, user_id=user.pk, role=ctx.role, clinic_id=ctx.clinic_id, revision=ctx.revision,
        login_channel=ctx.login_channel,
    )
    if ctx.role == 'MANAGER':
        if not ctx.clinic_id:
            return []
        clinics = authorized_clinics(user, 'MANAGER').filter(pk=ctx.clinic_id).order_by()
        current = current.filter(clinic_id__in=clinics)
    elif ctx.clinic_id:
        return []
    else:
        clinics = Clinic.objects.filter(is_active=True).order_by()
        grants = raw_bindings(user).filter(role='HQ', scope_kind='CHAIN', clinic_id__isnull=True)
        current = current.filter(Exists(grants))
    try:
        with transaction.atomic():
            if not current.exists():
                return []
            cards = _metrics(user, ctx, clinics, timezone.now())
            return cards if current.exists() else []
    except DatabaseError:
        # An unavailable optional count must not alter actions or disclose query details.
        return []

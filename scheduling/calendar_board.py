"""Read-only daily counts and front-desk board projections."""
from collections import defaultdict
from datetime import timedelta

from django.db.models import Count, Exists, OuterRef, Prefetch, Q
from django.db.models.functions import Right

from adc_core.rules import BUSINESS_TZ, CLOSED_STATUSES, OCCUPYING_STATUSES, STATUS_LABELS
from coordination.models import WaitOffer
from patients.selectors import active_same_names_in_clinic
from registry.models import Dentist
from registry.profile_services import valid_affiliation
from scheduling.models import AvailabilitySlot, Visit
from scheduling.resource_models import BookingService, ResourcePlan, ServiceRequirement
from scheduling.worklists import day_bounds, with_record_start


STEP = timedelta(minutes=15)
STATUS_TONES = {
    'SCHEDULED': 'info', 'CHECKED_IN': 'warn', 'IN_CARE': 'ok', 'NO_SHOW': 'warn',
    'COMPLETED': 'muted', 'CLOSED_NO_TREATMENT': 'muted', 'CANCELLED': 'muted', 'RESCHEDULED': 'muted',
}


def free_intervals(start, end, occupied):
    """Subtract a union of half-open intervals; overlapping promises count once."""
    result = []
    cursor = start
    for left, right in sorted(occupied):
        left, right = max(left, start), min(right, end)
        if right <= cursor or left >= end:
            continue
        if left > cursor:
            result.append((cursor, left))
        cursor = max(cursor, right)
    if cursor < end:
        result.append((cursor, end))
    return result


def candidate_starts(slot_start, lower, upper, duration, observed_at):
    start = slot_start + ((lower - slot_start) // STEP) * STEP
    if start < lower or start <= observed_at:
        start += STEP
    while start + duration <= upper:
        yield start
        start += STEP


def _clinic_services(clinic_id, resources):
    services = BookingService.objects.filter(department__clinic_id=clinic_id, department__is_active=True,
        is_active=True).select_related('department__clinic').prefetch_related(
            Prefetch('dentists', queryset=Dentist.objects.filter(is_active=True).only('pk')),
            Prefetch('requirements', queryset=ServiceRequirement.objects.order_by('category')),
        ).order_by('duration_minutes', 'pk')
    by_dentist = defaultdict(list)
    for service in services:
        dentist_ids = {dentist.pk for dentist in service.dentists.all()}
        resources.eligible_dentists[service.pk] = dentist_ids
        resources.requirements[service.pk] = list(service.requirements.all())
        for dentist_id in dentist_ids:
            by_dentist[dentist_id].append(service)
    return by_dentist


def _local_busy(clinic_id, begin, end, observed_at):
    busy = defaultdict(list)
    visits = Visit.objects.filter(
        clinic_id=clinic_id, status__in=OCCUPYING_STATUSES, scheduled_start__lt=end, scheduled_end__gt=begin,
    ).values_list('dentist_id', 'scheduled_start', 'scheduled_end')
    offers = WaitOffer.objects.filter(
        slot__clinic_id=clinic_id, state='PENDING', expires_at__gt=observed_at, starts_at__lt=end, ends_at__gt=begin,
    ).values_list('slot__dentist_id', 'starts_at', 'ends_at')
    for dentist_id, start, finish in list(visits) + list(offers):
        busy[dentist_id].append((start, finish))
    return busy


def _bookable_gap(resources, slot, lower, upper, services, observed_at):
    if resources.policy is None:
        # The established unconfigured-clinic path uses thirty-minute bookings.
        duration = timedelta(minutes=30)
        return any(not resources.roster_enforced or
                   valid_affiliation(resources.affiliations.get(slot.dentist_id), start, start + duration)
                   for start in candidate_starts(slot.starts_at, lower, upper, duration, observed_at))
    for service in services.get(slot.dentist_id, ()):
        duration = timedelta(minutes=service.duration_minutes)
        for start in candidate_starts(slot.starts_at, lower, upper, duration, observed_at):
            if resources.bundles(service, slot.dentist_id, start, start + duration, limit=1):
                return True
    return False


def _free_count(clinic_id, begin, end, resources, observed_at):
    if end <= observed_at or (resources.policy is not None and not resources.ready):
        return 0
    slots = AvailabilitySlot.objects.filter(clinic_id=clinic_id, is_active=True, booking_paused=False,
        dentist__is_active=True, starts_at__lt=end, ends_at__gt=max(begin, observed_at))
    services = _clinic_services(clinic_id, resources) if resources.ready else {}
    busy = _local_busy(clinic_id, begin, end, observed_at)
    count = 0
    for slot in slots:
        windows = free_intervals(max(begin, observed_at, slot.starts_at), min(end, slot.ends_at), busy[slot.dentist_id])
        count += sum(_bookable_gap(resources, slot, lower, upper, services, observed_at) for lower, upper in windows)
    return count


def daily_totals(clinic_id, day, resources, observed_at):
    begin, end = day_bounds(day)
    visits = with_record_start(Visit.objects.filter(
        clinic_id=clinic_id, scheduled_start__gte=begin, scheduled_start__lt=end,
    ))
    metrics = visits.aggregate(
        appointments=Count('pk'),
        waiting=Count('pk', filter=Q(status='CHECKED_IN', record_started_at__isnull=True)),
        in_care=Count('pk', filter=Q(status='CHECKED_IN', record_started_at__isnull=False)),
        completed=Count('pk', filter=Q(status__in=CLOSED_STATUSES)),
    )
    return {**metrics, 'free': _free_count(clinic_id, begin, end, resources, observed_at)}


def _board_visits(clinic_id, slot_ids, begin, end):
    visits = Visit.objects.filter(clinic_id=clinic_id, availability_slot_id__in=slot_ids,
                                  scheduled_start__lt=end, scheduled_end__gt=begin)
    same_name = active_same_names_in_clinic(clinic_id, name=OuterRef('patient__name'), patient_id=OuterRef('patient_id'))
    visits = with_record_start(visits).annotate(
        same_name=Exists(same_name), number_tail=Right('patient__patient_no', 8),
    ).values(
        'pk', 'number_tail', 'availability_slot_id', 'dentist_id', 'scheduled_start',
        'scheduled_end', 'status', 'attended_at', 'record_started_at', 'patient__name', 'same_name',
    ).order_by('scheduled_start', 'pk')
    return list(visits)


def _board_plans(clinic_id, visits, offers):
    plans = ResourcePlan.objects.filter(
        Q(visit_id__in=visits) | Q(offer_id__in=offers), is_current=True,
        service__department__clinic_id=clinic_id, room__department__clinic_id=clinic_id,
    ).values('visit_id', 'offer_id', 'room_id', 'room__name', 'service__name',
             'snapshot__room__name', 'snapshot__service__name')
    return {(kind, plan[f'{kind}_id']): plan for plan in plans
            for kind in ('visit', 'offer') if plan[f'{kind}_id'] is not None}


def _minutes(value, day_start):
    return int((value - day_start).total_seconds() // 60)


def _board_room_columns(lane):
    by_room = {}
    for kind in ('visits', 'offers'):
        for event in lane[kind]:
            column = by_room.setdefault(event['room_id'], {
                'dentist': lane['dentist'], 'shifts': lane['shifts'], 'room': event['room'], 'visits': [], 'offers': [],
            })
            column[kind].append(event)
    if not by_room:
        return [{**lane, 'room': None}]
    return sorted(by_room.values(), key=lambda entry: (not entry['room'], entry['room'] or ''))


def day_board(clinic_id, day, rows, observed_at):
    begin, end = day_bounds(day)
    slots = {row['slot'].pk: row['slot'] for row in rows}
    if not slots:
        return None
    lanes = {}
    visits = _board_visits(clinic_id, slots, begin, end)
    offer_ids = [event['id'] for row in rows for event in row['events'] if event['kind'] == 'offer']
    plans = _board_plans(clinic_id, [row['pk'] for row in visits], offer_ids)
    for row in rows:
        slot = row['slot']
        lane = lanes.setdefault(slot.dentist_id, {'dentist': slot.dentist.name, 'visits': [], 'offers': [], 'shifts': []})
        lane['shifts'].append({
            'start': max(begin, slot.starts_at), 'end': min(end, slot.ends_at),
            'available': slot.is_active and not slot.booking_paused,
            'label': '已停用' if not slot.is_active else '暂停新增' if slot.booking_paused else '出诊',
        })
        for event in row['events']:
            if event['kind'] == 'offer':
                plan = plans.get(('offer', event['id']), {})
                lane['offers'].append({
                    **event, 'room_id': plan.get('room_id'), 'room': plan.get('snapshot__room__name') or plan.get('room__name'),
                    'from_minute': max(0, _minutes(event['start'], begin)),
                    'to_minute': min(1440, _minutes(event['end'], begin)),
                })
    for visit in visits:
        lane = lanes[slots[visit['availability_slot_id']].dentist_id]
        status = 'IN_CARE' if visit['status'] == 'CHECKED_IN' and visit['record_started_at'] else visit['status']
        plan = plans.get(('visit', visit['pk']), {})
        room = plan.get('snapshot__room__name') or plan.get('room__name')
        arrival = visit['attended_at'] if status == 'CHECKED_IN' else None
        lane['visits'].append({
            'id': visit['pk'], 'name': visit['patient__name'], 'same_name': visit['same_name'],
            'number_tail': visit['number_tail'],
            'start': visit['scheduled_start'], 'end': visit['scheduled_end'], 'room': room, 'room_id': plan.get('room_id'),
            'service': plan.get('snapshot__service__name') or plan.get('service__name'),
            'status': status, 'tone': STATUS_TONES[status],
            'label': {'CHECKED_IN': '候诊中', 'IN_CARE': '诊疗中'}.get(status) or STATUS_LABELS[status],
            'arrival': arrival,
            'waiting_minutes': _minutes(observed_at, arrival) if arrival and arrival <= observed_at else None,
            'from_minute': max(0, _minutes(visit['scheduled_start'], begin)),
            'to_minute': min(1440, _minutes(visit['scheduled_end'], begin)),
        })
    # Keep the expected 08:00–20:00 frame and expand for starts outside that range.
    first = min(480, min(_minutes(slot.starts_at, begin) for slot in slots.values()))
    last = max(1200, max(_minutes(slot.ends_at, begin) for slot in slots.values()))
    first = max(0, (first // 30) * 30)
    last = min(1440, ((last + 29) // 30) * 30)
    for lane in lanes.values():
        for shift in lane['shifts']:
            shift['from_minute'] = _minutes(shift['start'], begin)
            shift['to_minute'] = _minutes(shift['end'], begin)
    now_minute = _minutes(observed_at, begin)
    return {
        'lanes': [column for lane in lanes.values() for column in _board_room_columns(lane)], 'first': first, 'last': last,
        'ticks': [(minute, f'{minute // 60:02d}:{minute % 60:02d}') for minute in range(first, last + 1, 30)],
        'today': observed_at.astimezone(BUSINESS_TZ).date() == day,
        'current_minute': now_minute,
    }

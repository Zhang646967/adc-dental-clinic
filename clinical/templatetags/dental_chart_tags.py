"""FDI reference geometry and visit-scoped chart markers for staff pages."""
from collections import defaultdict

from django import template
from django.core.exceptions import PermissionDenied
from django.db.models import OuterRef, Subquery

from adc_core.snapshots import reporting_snapshot
from clinical.authority import require_visit_authority
from clinical.plan_locks import readable_services
from clinical.plan_models import PerformedProcedure, PlanStepVersion, PlanVersion, TreatmentPlan
from clinical.tooth_rules import DENTITIONS, PERMANENT, PRIMARY

register = template.Library()

QUADRANTS = (
    (1, '右上'), (2, '左上'), (4, '右下'), (3, '左下'),
    (5, '右上'), (6, '左上'), (8, '右下'), (7, '左下'),
)
PERMANENT_NAMES = ('中切牙', '侧切牙', '尖牙', '第一前磨牙', '第二前磨牙', '第一磨牙', '第二磨牙', '第三磨牙')
PRIMARY_NAMES = ('乳中切牙', '乳侧切牙', '乳尖牙', '第一乳磨牙', '第二乳磨牙')
SURFACE_LABEL = {'M': '近中', 'D': '远中', 'B': '颊唇', 'L': '舌腭', 'I': '切缘', 'O': '咬合'}
STATUS = {
    'missing': ('缺', '已记录牙齿缺失'),
    'done': ('完', '实际处置已完成'),
    'plan': ('计', '治疗计划'),
    'finding': ('查', '检查发现'),
}
FDI = {str(number) for number in PERMANENT + PRIMARY}


def current_plan_teeth(actor, visit):
    latest = PlanVersion.objects.filter(plan_id=OuterRef('pk')).order_by('-revision').values('pk')[:1]
    plans = list(TreatmentPlan.objects.filter(origin_encounter__visit=visit).select_related('draft')
                 .annotate(chart_version=Subquery(latest)).order_by('-pk')[:30])
    if not plans:
        return []
    allowed = readable_services(actor, visit.clinic_id)
    confirmed = defaultdict(list)
    for step in PlanStepVersion.objects.filter(version_id__in=[p.chart_version for p in plans if p.chart_version]).values(
            'version_id', 'service_id', 'tooth'):
        confirmed[step['version_id']].append(step)

    result = []
    for plan in plans:
        rows = confirmed[plan.chart_version]
        draft = getattr(plan, 'draft', None)
        draft_rows = draft.payload['steps'] if draft else []
        all_services = {row['service_id'] for row in rows} | {row['service'] for row in draft_rows}
        if all_services <= allowed:
            result.extend(row['tooth'] for row in (draft_rows if draft else rows))
    return result


def visit_markers(context):
    """Only typed locations from the currently authorized encounter reach the chart."""
    markers = defaultdict(set)
    request = context.get('request')
    if not request or not request.user.is_authenticated:
        return markers
    actor = request.user
    visit = context['visit']

    def mark(number, status_name):
        if str(number) in FDI:
            markers[str(number)].add(status_name)

    with reporting_snapshot():
        try:
            require_visit_authority(actor, visit, 'READ', always=True)
        except PermissionDenied:
            return markers
        historical_plan = context.get('is_current') is False
        if not historical_plan:
            record = context.get('clinical_record')
            findings = context.get('findings', record.findings.values('tooth', 'kind') if record else ())
            for row in findings:
                mark(row['tooth'], 'missing' if row['kind'] == 'MISSING' else 'finding')
        if context.get('viewing_version'):
            return markers
        payload = context.get('plan_payload')
        planned = (row['tooth'] for row in payload['steps']) if payload else current_plan_teeth(actor, visit)
        for number in planned:
            mark(number, 'plan')
        if historical_plan:
            return markers
        completed = PerformedProcedure.objects.filter(encounter__visit=visit, state='ACTIVE', progress='COMPLETE')
        for number in completed.exclude(tooth=None).values_list('tooth', flat=True):
            mark(number, 'done')
    return markers


def quadrant(number, position, markers):
    primary = number > 4
    names = PRIMARY_NAMES if primary else PERMANENT_NAMES
    right = position.startswith('右')
    upper = position.endswith('上')
    offsets = range(len(names), 0, -1) if right else range(1, len(names) + 1)
    teeth = []
    for offset in offsets:
        fdi = str(10 * number + offset)
        statuses = [kind for kind in STATUS if kind in markers.get(fdi, ())]
        surfaces = (('B', 'D' if right else 'M', 'M' if right else 'D', 'L') if upper else
                    ('L', 'D' if right else 'M', 'M' if right else 'D', 'B'))
        shape = 'incisor' if offset <= 2 else 'canine' if offset == 3 else 'premolar' if offset <= 5 and not primary else 'molar'
        teeth.append({
            'number': fdi, 'label': position + names[offset - 1] + ' ' + fdi, 'shape': shape,
            'status': statuses[0] if statuses else '', 'statuses': ' '.join(statuses),
            'status_caption': '、'.join(STATUS[kind][1] for kind in statuses),
            'status_short': STATUS[statuses[0]][0] if statuses else '',
            'top': surfaces[0], 'left': surfaces[1], 'right': surfaces[2], 'bottom': surfaces[3],
            'center': 'I' if offset <= 3 else 'O',
        })
    return {'number': number, 'label': position, 'teeth': teeth}


@register.inclusion_tag('clinical/_odontogram.html', takes_context=True)
def dental_chart(context, editable, structured=False, text_annotation=True):
    """Render a static reference with an optional enhancement for existing fields."""
    payload = context.get('payload') or {}
    record = context.get('clinical_record')
    dentition = payload.get('dentition', getattr(record, 'dentition', 'UNASSESSED'))
    markers = visit_markers(context) if context.get('clinical_available', True) else {}
    return chart_context(dentition, markers) | {
        'chart_editable': editable and not context.get('adc_read_only'),
        'chart_structured': structured,
        'chart_text_annotation': text_annotation,
    }


@register.inclusion_tag('clinical/_odontogram.html')
def chairside_dental_chart(record, findings=(), steps=()):
    """Use only confirmed, already-projected rows in the communication view."""
    markers = defaultdict(set)
    for finding in findings:
        markers[str(finding['tooth'])].add('missing' if finding['kind'] == 'MISSING' else 'finding')
    for step in steps:
        if step.tooth:
            markers[str(step.tooth)].add('plan')
    return chart_context(getattr(record, 'dentition', 'UNASSESSED'), markers) | {'chart_presentation': True}


def chart_context(dentition, markers):
    groups = [quadrant(number, position, markers) for number, position in QUADRANTS]
    return {
        'chart_mode': dentition if dentition in DENTITIONS and dentition != 'UNASSESSED' else 'MIXED',
        'dentitions': [(kind, DENTITIONS[kind], groups[begin:end]) for kind, begin, end in
                       (('PERMANENT', 0, 4), ('PRIMARY', 4, 8))],
        'surface_labels': SURFACE_LABEL,
        'legend': STATUS,
    }

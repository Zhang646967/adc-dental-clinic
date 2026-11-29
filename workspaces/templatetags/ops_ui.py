"""Presentation tones for existing queue states."""
from django import template

register = template.Library()

TONES = {
    'PENDING': 'warn', 'READY': 'warn', 'STALE': 'warn', 'DRAFT': 'warn',
    'APPROVED': 'ok', 'CONFIRMED': 'ok', 'POSTED': 'ok', 'REVIEWED': 'ok',
    'REJECTED': 'danger', 'RETURNED': 'danger',
    'OPEN': 'info', 'CLAIMED': 'info', 'IMPORTED': 'info',
    'CLOSED': 'muted', 'WITHDRAWN': 'muted', 'CANCELLED': 'muted',
    # Examination queues already carry curated progress and publication labels.
    '待执行检查': 'warn', '待登记结果': 'info', '待独立审核': 'warn',
    '患者可查阅': 'ok', '审核通过': 'ok', '结果已退回': 'danger',
}


@register.filter
def queue_tone(state):
    return TONES.get(state, 'muted')

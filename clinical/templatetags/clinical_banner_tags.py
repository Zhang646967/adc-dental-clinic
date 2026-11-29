"""Render the read-only safety projection from an authorized visit template."""
from django import template

from clinical.banner import patient_safety_banner

register = template.Library()


@register.inclusion_tag('clinical/_patient_safety_banner.html', takes_context=True)
def clinical_safety_banner(context, visit):
    request = context.get('request')
    return {'safety': patient_safety_banner(request, visit) if request else None}

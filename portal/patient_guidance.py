"""General visit preparation and departure prompts by published service category."""

from portal.service_catalogue import public_profile
from scheduling.resource_models import ServicePresentation


_PREPARE = {
    'CHECKUP': '带上已有的检查资料，记下不适出现的时间和这次想咨询的问题。',
    'PREVENTION': '有牙龈出血、敏感或既往洁治不适时，请在检查前告知医师。',
    'RESTORATION': '记录不适的位置和诱因。如有既往补牙、修复或影像资料，可带来核对。',
    'REPLACEMENT': '带上已有的修复记录，并告诉医师目前咀嚼或清洁遇到的困难。',
}
_DEPART = {
    'CHECKUP': '核对是否需要进一步检查或复查，并保存本次报告和复诊安排。',
    'PREVENTION': '按医师指导进行日常清洁，核对是否需要安排牙龈复查。',
    'RESTORATION': '核对修复后饮食、清洁及复查要求。若咬合持续不适，请联系原门店。',
    'REPLACEMENT': '核对修复体清洁、维护及复诊要求。若出现松动或不适，请联系原门店。',
}


def guidance_for(visit, plan, *, completed):
    category = ''
    if plan and plan.service_id:
        try:
            profile = public_profile(plan.service_id)
        except ServicePresentation.DoesNotExist:
            pass
        else:
            if profile.service.department.clinic_id == visit.clinic_id:
                category = profile.category
    if completed:
        fallback = '查阅本次书面告知，核对复诊安排。如实际接受过拔牙等处置，请按该项医嘱护理。'
        return {'title': '离院后注意事项', 'detail': _DEPART.get(category, fallback)}
    fallback = '带上已有就诊资料。如需特殊准备，请在到诊前联系门店核对。'
    return {'title': '到诊前准备', 'detail': _PREPARE.get(category, fallback)}

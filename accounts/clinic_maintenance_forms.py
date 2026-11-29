from decimal import Decimal

from django import forms

from accounts.clinic_maintenance import DUTIES
from clinical.prescription_models import PrescriptionCatalogueItem
from registry.module_activation_models import ModuleCode, OperatingMode
from supplies.models import StockItem


def _number(label, *, required=True):
    return forms.IntegerField(label=label, min_value=1, required=required, widget=forms.Select)


def _text(label, size):
    return forms.CharField(label=label, max_length=size)


class ConfirmForm(forms.Form):
    proposal_token = forms.CharField(max_length=16384, widget=forms.HiddenInput)
    flow = forms.CharField(max_length=12, widget=forms.HiddenInput)
    password = forms.CharField(label='本人工作账号密码', strip=False, max_length=256,
                               widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'}))
    confirmed = forms.BooleanField(label='我已核对上述内容和办理依据，确认执行')


class ActivationRequestForm(forms.Form):
    module_code = forms.ChoiceField(label='门店能力', choices=ModuleCode.choices)
    operating_mode = forms.ChoiceField(label='目标状态', choices=OperatingMode.choices)
    reason = forms.CharField(label='办理依据', min_length=4, max_length=500,
        help_text='请填写机构依据，避免患者资料、联系方式或账号凭据。')


class ActivationReviewForm(forms.Form):
    request_id = _number('申请编号')
    decision = forms.ChoiceField(label='复核结果', choices=(('', '请选择复核决定'), ('approve', '通过'), ('reject', '驳回')))


class ProjectForm(forms.Form):
    project = _number('检查项目编号')
    action = forms.ChoiceField(label='办理事项', choices=(('', '请选择启用或暂停'), ('ENABLE', '启用'), ('DISABLE', '暂停')))


class DrugForm(forms.Form):
    code = _text('原始目录编号', 30)
    name = _text('品项名称', 100)
    strength = _text('规格', 60)
    dose_unit = _text('剂量单位', 16)
    unit = _text('库存计量单位', 16)
    route = forms.ChoiceField(label='用法类别', choices=PrescriptionCatalogueItem.Route.choices)
    price = forms.DecimalField(label='本店单位计价', min_value=Decimal('0.01'), max_digits=10, decimal_places=2)


class SupplyForm(forms.Form):
    code = _text('原始目录编号', 30)
    name = _text('品项名称', 100)
    unit = _text('库存计量单位', 16)
    kind = forms.ChoiceField(label='目录类别', choices=[(kind, kind.label) for kind in (
        StockItem.Kind.MATERIAL, StockItem.Kind.IMPLANT)])


class CatalogueStatusForm(forms.Form):
    item = _number('目录品项编号')
    ACTIONS = (('ENABLE_DRUG', '启用药品'), ('DISABLE_DRUG', '停用药品'),
               ('ENABLE_SUPPLY', '启用耗材'), ('DISABLE_SUPPLY', '停用耗材'))
    action = forms.ChoiceField(label='办理事项', choices=ACTIONS)


class DutyForm(forms.Form):
    kind = forms.ChoiceField(label='专项职责', choices=[(key, duty[0]) for key, duty in DUTIES.items()])
    staff = _number('员工账号编号')
    project = _number('检查项目编号（检查审核必填）', required=False)

    def clean(self):
        data = super().clean()
        if (data.get('kind') == 'EXAM_REVIEW') != bool(data.get('project')):
            self.add_error('project', '只有检查报告审核需要填写检查项目编号。')
        return data


class DutyGrantForm(DutyForm):
    start = forms.DateTimeField(label='生效时间（北京时间）', widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}))
    end = forms.DateTimeField(label='失效时间（北京时间）', widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}))
    reference = _text('已核验的职责依据编号', 120)

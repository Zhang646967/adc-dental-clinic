"""Current clinic capability states and retained independent decisions."""
from django.conf import settings
from django.db import models
from django.db.models import F, Q


class ModuleCode(models.TextChoices):
    PRESCRIPTION = 'PRESCRIPTION', '开方与审方'
    DISPENSING = 'DISPENSING', '调配与发药'
    SUPPLIES_NURSING = 'SUPPLIES_NURSING', '耗材与护理'
    INSURANCE_ESTIMATION = 'INSURANCE_ESTIMATION', '院内医保测算'


class OperatingMode(models.TextChoices):
    DISABLED = 'DISABLED', '停用'
    REHEARSAL = 'REHEARSAL', '演练'
    PRODUCTION = 'PRODUCTION', '正式启用'


class ReviewState(models.TextChoices):
    PENDING = 'PENDING', '待复核'
    APPROVED = 'APPROVED', '已通过'
    REJECTED = 'REJECTED', '已驳回'


class ClinicModuleActivation(models.Model):
    Module = ModuleCode
    Mode = OperatingMode

    clinic = models.ForeignKey('registry.Clinic', on_delete=models.PROTECT, related_name='module_activations')
    module_code = models.CharField(max_length=24, choices=ModuleCode.choices)
    operating_mode = models.CharField(max_length=12, choices=OperatingMode.choices, default=OperatingMode.DISABLED)
    operating_revision = models.PositiveIntegerField(default=1)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    reason = models.CharField(max_length=500)
    operation_id = models.UUIDField(unique=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'adc_clinic_module_activation'
        constraints = [
            models.UniqueConstraint(fields=['clinic', 'module_code'], name='clinic_module_activation_key'),
            models.CheckConstraint(condition=~Q(requested_by=F('reviewed_by')), name='clinic_module_activation_two_people'),
            models.CheckConstraint(condition=Q(module_code__in=ModuleCode.values, operating_mode__in=OperatingMode.values,
                                             operating_revision__gte=1), name='clinic_module_activation_values'),
        ]


class ClinicModuleActivationRequest(models.Model):
    Module = ModuleCode
    Mode = OperatingMode
    State = ReviewState

    clinic = models.ForeignKey('registry.Clinic', on_delete=models.PROTECT, related_name='module_activation_requests')
    module_code = models.CharField(max_length=24, choices=ModuleCode.choices)
    operating_mode = models.CharField(max_length=12, choices=OperatingMode.choices)
    based_on_revision = models.PositiveIntegerField()
    state = models.CharField(max_length=10, choices=ReviewState.choices, default=ReviewState.PENDING)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+', null=True, blank=True)
    reason = models.CharField(max_length=500)
    operation_id = models.UUIDField(unique=True)
    review_operation_id = models.UUIDField(unique=True, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'adc_clinic_module_activation_request'
        constraints = [
            models.UniqueConstraint(fields=['clinic', 'module_code'], condition=Q(state=ReviewState.PENDING),
                                    name='clinic_module_request_one_pending'),
            models.CheckConstraint(condition=Q(module_code__in=ModuleCode.values, operating_mode__in=OperatingMode.values),
                                   name='clinic_module_request_values'),
            models.CheckConstraint(condition=Q(reviewed_by__isnull=True) | ~Q(requested_by=F('reviewed_by')),
                                   name='clinic_module_request_two_people'),
            models.CheckConstraint(condition=(
                Q(state=ReviewState.PENDING, reviewed_by__isnull=True, reviewed_at__isnull=True,
                  review_operation_id__isnull=True) |
                Q(state__in=[ReviewState.APPROVED, ReviewState.REJECTED], reviewed_by__isnull=False,
                  reviewed_at__isnull=False, review_operation_id__isnull=False)
            ), name='clinic_module_request_review_state'),
        ]

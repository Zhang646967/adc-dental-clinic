from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q
from adc_core.rules import ROLE_CHOICES, SCOPE_CHOICES
from accounts.external_models import ExternalIdentity, LocalIdentityCode, AccountPhone, AccountIdentityEvent, SmsChallenge, WebLoginTicket
from accounts.mfa_models import MfaRecoveryCode, TotpCredential

class UserAccount(AbstractUser):
    dentist = models.OneToOneField("registry.Dentist", on_delete=models.PROTECT, null=True, blank=True)
    session_epoch = models.PositiveIntegerField(default=1)
    class Meta:
        db_table = "adc_user"
        verbose_name = "系统账号"
        verbose_name_plural = "系统账号"
        constraints = [models.CheckConstraint(condition=Q(session_epoch__gte=1), name="account_session_epoch_positive")]

class RoleAssignment(models.Model):
    user = models.ForeignKey("accounts.UserAccount", on_delete=models.PROTECT, related_name="role_assignments")
    role = models.CharField(max_length=16, choices=ROLE_CHOICES)
    scope_kind = models.CharField(max_length=16, choices=SCOPE_CHOICES)
    clinic = models.ForeignKey("registry.Clinic", on_delete=models.PROTECT, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    can_verify_patient_relationships = models.BooleanField(default=False)
    can_verify_medical_proxy_identity = models.BooleanField(default=False)
    can_verify_record_copies = models.BooleanField(default=False)
    class Meta:
        db_table = "adc_role_assignment"
        constraints = [
            models.CheckConstraint(condition=Q(can_verify_record_copies=False) | Q(role='FRONT_DESK',scope_kind='CLINIC',clinic__isnull=False),name='copy_frontdesk_duty'),
            models.CheckConstraint(condition=Q(can_verify_medical_proxy_identity=False) | Q(role='FRONT_DESK',scope_kind='CLINIC',clinic__isnull=False), name='medical_proxy_frontdesk_duty'),
            models.CheckConstraint(condition=Q(can_verify_patient_relationships=False) | Q(role='FRONT_DESK', scope_kind='CLINIC', clinic__isnull=False), name='identity_reviewer_frontdesk'),
            models.CheckConstraint(condition=(Q(role__in=["FRONT_DESK", "MANAGER", "PHARMACIST", "NURSE"], scope_kind="CLINIC", clinic__isnull=False) | Q(role="DENTIST", scope_kind="SELF_DENTIST", clinic__isnull=True) | Q(role__in=["HQ", "FINANCE"], scope_kind="CHAIN", clinic__isnull=True) | Q(role="SYSADMIN", scope_kind="TECHNICAL", clinic__isnull=True)), name="role_scope_valid"),
            models.UniqueConstraint(fields=["user", "role", "scope_kind", "clinic"], condition=Q(clinic__isnull=False), name="role_clinic_unique"),
            models.UniqueConstraint(fields=["user", "role", "scope_kind"], condition=Q(clinic__isnull=True), name="role_noclinic_unique"),
        ]

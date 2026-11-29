from django.db import models
from django.db.models import Q


class TotpCredential(models.Model):
    user = models.OneToOneField("accounts.UserAccount", on_delete=models.CASCADE, related_name="totp_credential")
    encrypted_secret = models.CharField(max_length=128, blank=True)
    is_active = models.BooleanField(default=False)
    last_used_step = models.PositiveBigIntegerField(null=True, blank=True)
    failure_count = models.PositiveSmallIntegerField(default=0)
    failure_window_started_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "adc_totp_credential"
        constraints = [models.CheckConstraint(
            condition=Q(is_active=True) & ~Q(encrypted_secret="")
            | Q(is_active=False, last_used_step__isnull=True, encrypted_secret=""),
            name="account_totp_credential_state",
        )]


class MfaRecoveryCode(models.Model):
    credential = models.ForeignKey(TotpCredential, on_delete=models.CASCADE, related_name="recovery_codes")
    salted_hash = models.CharField(max_length=97)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "adc_mfa_recovery_code"

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.models import BaseModel
from apps.common.storages import private_storage
from apps.common.validators import document_validator
from apps.competitions.models import Season
from apps.memorandums.models import Memorandum
from apps.oral_rounds.models import OralRound
from apps.teams.models import Team


class AppealStatus(models.TextChoices):
    """TZ FR-APL-003."""

    SUBMITTED = "submitted", _("Submitted")
    UNDER_REVIEW = "under_review", _("Under Review")
    INFO_REQUESTED = "info_requested", _("Additional Information Requested")
    SATISFIED = "satisfied", _("Satisfied")
    REJECTED = "rejected", _("Rejected")
    CLOSED = "closed", _("Closed")


class Appeal(BaseModel):
    """TZ §12.11: qoidabuzarlik bo'yicha e'tiroz (hakam bahosiga emas — FR-APL-002)."""

    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="appeals")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="appeals")
    related_team = models.ForeignKey(
        Team, null=True, blank=True, on_delete=models.SET_NULL, related_name="appeals_against"
    )
    related_round = models.ForeignKey(
        OralRound, null=True, blank=True, on_delete=models.SET_NULL, related_name="appeals"
    )
    description = models.TextField()
    requested_action = models.TextField(blank=True)
    status = models.CharField(
        max_length=20, choices=AppealStatus.choices, default=AppealStatus.SUBMITTED
    )
    submitted_at = models.DateTimeField(auto_now_add=True)
    decision = models.TextField(blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self) -> str:
        return f"Appeal — {self.team.anonymous_code or self.team.name}"


class AppealEvidence(BaseModel):
    appeal = models.ForeignKey(Appeal, on_delete=models.CASCADE, related_name="evidence")
    file = models.FileField(
        storage=private_storage,
        upload_to="appeals/%Y/",
        validators=[document_validator],
    )
    description = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name_plural = _("appeal evidence")

    def __str__(self) -> str:
        return f"Evidence — {self.appeal}"


class PenaltyType(models.TextChoices):
    LATE_SUBMISSION = "late_submission", _("Late Submission")
    RULE_VIOLATION = "rule_violation", _("Rule Violation")
    ANONYMITY_BREACH = "anonymity_breach", _("Anonymity Breach")
    ETHICS = "ethics", _("Ethics Violation")
    OTHER = "other", _("Other")


class Penalty(BaseModel):
    """TZ §12.11: jarima — memorandum, raund yoki e'tiroz bilan bog'lanishi mumkin."""

    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="penalties")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="penalties")
    memorandum = models.ForeignKey(
        Memorandum, null=True, blank=True, on_delete=models.SET_NULL, related_name="penalties"
    )
    oral_round = models.ForeignKey(
        OralRound, null=True, blank=True, on_delete=models.SET_NULL, related_name="penalties"
    )
    appeal = models.ForeignKey(
        Appeal, null=True, blank=True, on_delete=models.SET_NULL, related_name="penalties"
    )
    type = models.CharField(max_length=30, choices=PenaltyType.choices, default=PenaltyType.OTHER)
    points = models.DecimalField(max_digits=6, decimal_places=2)
    reason = models.TextField()
    applied_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = _("penalties")

    def __str__(self) -> str:
        return f"{self.get_type_display()} — {self.points} pts"

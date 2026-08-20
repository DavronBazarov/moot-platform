from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.models import BaseModel
from apps.common.storages import private_storage
from apps.common.validators import document_validator
from apps.competitions.models import Season
from apps.teams.models import Team


class Side(models.TextChoices):
    """TZ FR-MEM-001: har bir jamoa ikkala tomon uchun alohida memorandum topshiradi."""

    CLAIMANT = "claimant", _("Claimant")
    RESPONDENT = "respondent", _("Respondent")


class MemorandumStatus(models.TextChoices):
    """TZ §11.2 soddalashtirilgan memorandum holati."""

    NOT_SUBMITTED = "not_submitted", _("Not Submitted")
    SUBMITTED = "submitted", _("Submitted")
    DISQUALIFIED = "disqualified", _("Written Stage Disqualified")


class AnonymityStatus(models.TextChoices):
    PENDING = "pending", _("Pending Check")
    PASSED = "passed", _("Passed")
    FLAGGED = "flagged", _("Flagged for Review")


class Memorandum(BaseModel):
    """TZ §12.8: jamoaning bir tomon uchun memorandumi."""

    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="memorandums")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="memorandums")
    side = models.CharField(max_length=20, choices=Side.choices)
    status = models.CharField(
        max_length=30, choices=MemorandumStatus.choices, default=MemorandumStatus.NOT_SUBMITTED
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    late_minutes = models.PositiveIntegerField(default=0)
    penalty_points = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    penalty_overridden = models.BooleanField(default=False)
    active_version = models.ForeignKey(
        "MemorandumVersion",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="active_for",
    )
    anonymity_status = models.CharField(
        max_length=20, choices=AnonymityStatus.choices, default=AnonymityStatus.PENDING
    )
    # FR-MEM-008: favqulodda istisno — faqat admin, audit bilan
    late_exception_granted = models.BooleanField(default=False)
    late_exception_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["team", "side"]
        constraints = [
            models.UniqueConstraint(
                fields=["season", "team", "side"], name="uniq_memorandum_per_team_side"
            )
        ]

    def __str__(self) -> str:
        return f"{self.team.anonymous_code or self.team_id} — {self.get_side_display()}"


class ScanStatus(models.TextChoices):
    PENDING = "pending", _("Pending")
    CLEAN = "clean", _("Clean")
    INFECTED = "infected", _("Infected")
    ERROR = "error", _("Scan Error")


class MemorandumVersion(BaseModel):
    """TZ FR-MEM-003,004: har bir yuklash alohida versiya; oldingilari o'chirilmaydi."""

    memorandum = models.ForeignKey(Memorandum, on_delete=models.CASCADE, related_name="versions")
    version_number = models.PositiveIntegerField()
    pdf_file = models.FileField(storage=private_storage, upload_to="memorandums/%Y/")
    editable_file = models.FileField(storage=private_storage, upload_to="memorandums/%Y/")
    original_pdf_name = models.CharField(max_length=255)
    original_editable_name = models.CharField(max_length=255)
    pdf_size = models.PositiveBigIntegerField(default=0)
    editable_size = models.PositiveBigIntegerField(default=0)
    pdf_checksum = models.CharField(max_length=64, blank=True)
    editable_checksum = models.CharField(max_length=64, blank=True)
    malware_scan_status = models.CharField(
        max_length=20, choices=ScanStatus.choices, default=ScanStatus.PENDING
    )
    metadata_check_result = models.JSONField(default=dict, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    upload_started_at = models.DateTimeField(null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=False)

    class Meta:
        ordering = ["-version_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["memorandum", "version_number"], name="uniq_version_number"
            )
        ]

    def __str__(self) -> str:
        return f"{self.memorandum} v{self.version_number}"


class AIDeclaration(BaseModel):
    """TZ FR-MEM-006: sun'iy intellektdan foydalanish bayonoti."""

    memorandum = models.OneToOneField(
        Memorandum, on_delete=models.CASCADE, related_name="ai_declaration"
    )
    used_ai = models.BooleanField(_("AI tools were used"), default=False)
    tools = models.CharField(max_length=255, blank=True)
    purpose = models.CharField(max_length=255, blank=True)
    usage_description = models.TextField(blank=True)
    declaration_file = models.FileField(
        _("declaration file"),
        storage=private_storage,
        upload_to="ai_declarations/%Y/",
        null=True,
        blank=True,
        validators=[document_validator],
    )
    confirmed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    confirmed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"AI declaration — {self.memorandum}"

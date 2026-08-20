from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.models import BaseModel
from apps.common.validators import public_document_validator
from apps.competitions.models import Season
from apps.teams.models import Team


class CaseFile(BaseModel):
    """TZ FR-CLA-001, 005: Fabula fayli (versiyalar bilan; yakuniysi is_final)."""

    season = models.ForeignKey(
        Season,
        verbose_name=_("season"),
        on_delete=models.CASCADE,
        related_name="case_files",
    )
    title = models.CharField(_("title"), max_length=255)
    version = models.CharField(_("version"), max_length=50, default="1.0")
    language = models.CharField(_("language"), max_length=10, default="en")
    description = models.TextField(_("description"), blank=True)
    file = models.FileField(
        _("file"),
        upload_to="case_files/%Y/",
        validators=[public_document_validator],
    )
    is_final = models.BooleanField(_("final"), default=False)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]

    def __str__(self) -> str:
        return f"{self.title} v{self.version}"


class QuestionStatus(models.TextChoices):
    """TZ FR-CLA-002: savol holatlari."""

    SUBMITTED = "submitted", _("Submitted")
    UNDER_REVIEW = "under_review", _("Under Review")
    ACCEPTED = "accepted", _("Accepted")
    REJECTED = "rejected", _("Rejected")
    INCLUDED = "included", _("Included in Clarifications")


class ClarificationQuestion(BaseModel):
    """TZ FR-CLA-002,003: jamoa savoli — boshqa jamoalarga KO'RINMAYDI."""

    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="questions")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="questions")
    question = models.TextField()
    status = models.CharField(
        max_length=20, choices=QuestionStatus.choices, default=QuestionStatus.SUBMITTED
    )
    submitted_at = models.DateTimeField(auto_now_add=True)
    admin_note = models.TextField(blank=True)

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self) -> str:
        return f"Question from {self.team.anonymous_code or self.team.name}"


class ClarificationBatch(BaseModel):
    """TZ FR-CLA-004: izohlar to'plami — barcha jamoalarga bir vaqtda e'lon qilinadi."""

    class Status(models.TextChoices):
        DRAFT = "draft", _("Draft")
        PUBLISHED = "published", _("Published")

    season = models.ForeignKey(
        Season,
        verbose_name=_("season"),
        on_delete=models.CASCADE,
        related_name="clarification_batches",
    )
    title = models.CharField(_("title"), max_length=255)
    file = models.FileField(
        _("file"),
        upload_to="clarifications/%Y/",
        null=True,
        blank=True,
        validators=[public_document_validator],
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = _("clarification batches")

    def __str__(self) -> str:
        return self.title


class Clarification(BaseModel):
    """TZ FR-CLA-004: rasmiy izoh (savol-javob ko'rinishida, anonimlashtirilgan)."""

    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="clarifications")
    batch = models.ForeignKey(
        ClarificationBatch,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="clarifications",
    )
    question = models.ForeignKey(
        ClarificationQuestion,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="clarifications",
    )
    public_question = models.TextField(_("public wording of the question"))
    answer = models.TextField(_("answer"))
    display_order = models.PositiveIntegerField(_("display order"), default=0)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["display_order", "created_at"]

    def __str__(self) -> str:
        return f"Clarification #{self.display_order}"

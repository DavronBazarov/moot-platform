from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.models import BaseModel
from apps.judges.models import JudgeProfile
from apps.memorandums.models import Memorandum


class AssignmentStatus(models.TextChoices):
    ASSIGNED = "assigned", _("Assigned")
    COMPLETED = "completed", _("Completed")
    REASSIGNED = "reassigned", _("Reassigned")


class WrittenAssignment(BaseModel):
    """TZ FR-ASG-001..003: memorandum–hakam biriktirmasi (har memorandumga 2 hakam)."""

    memorandum = models.ForeignKey(Memorandum, on_delete=models.CASCADE, related_name="assignments")
    judge = models.ForeignKey(
        JudgeProfile, on_delete=models.CASCADE, related_name="written_assignments"
    )
    status = models.CharField(
        max_length=20, choices=AssignmentStatus.choices, default=AssignmentStatus.ASSIGNED
    )
    deadline = models.DateTimeField(null=True, blank=True)
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    reassigned_from = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="reassigned_to"
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["memorandum", "judge"], name="uniq_assignment_memorandum_judge"
            )
        ]

    def __str__(self) -> str:
        return f"{self.memorandum} → {self.judge}"


# TZ FR-WEV-002: mezonlar va maksimal ballar (jami 30)
CRITERIA_MAX = {
    "legal_analysis_score": 10,
    "facts_score": 5,
    "sources_score": 3,
    "structure_score": 5,
    "formatting_score": 7,
}


class WrittenEvaluation(BaseModel):
    """TZ FR-WEV-001..004: hakamning anonim yozma baholash varaqasi."""

    assignment = models.OneToOneField(
        WrittenAssignment, on_delete=models.CASCADE, related_name="evaluation"
    )
    legal_analysis_score = models.DecimalField(
        max_digits=4, decimal_places=2, null=True, blank=True
    )
    facts_score = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    sources_score = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    structure_score = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    formatting_score = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    total_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    comments = models.TextField(blank=True)
    anonymity_violation_flag = models.BooleanField(default=False)
    draft_saved_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    reopened_at = models.DateTimeField(null=True, blank=True)
    reopened_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reopened_evaluations",
    )
    reopen_reason = models.TextField(blank=True)

    @property
    def is_submitted(self) -> bool:
        return self.submitted_at is not None

    def __str__(self) -> str:
        return f"Evaluation — {self.assignment}"

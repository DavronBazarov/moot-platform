from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.models import BaseModel
from apps.competitions.models import Season
from apps.teams.models import Team, TeamMember


class ResultStatus(models.TextChoices):
    """TZ FR-RES-006: natija workflow."""

    CALCULATED = "calculated", _("Calculated")
    UNDER_REVIEW = "under_review", _("Under Review")
    APPROVED = "approved", _("Approved")
    PUBLISHED = "published", _("Published")


class TeamSeasonResult(BaseModel):
    """TZ §12.12: jamoaning mavsumdagi yakuniy natijasi (barcha hisoblar serverda)."""

    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="results")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="results")
    written_raw = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    written_percent = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    oral_raw = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    oral_percent = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    penalty_points = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    final_score = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    wins = models.PositiveSmallIntegerField(default=0)
    rank = models.PositiveSmallIntegerField(null=True, blank=True)
    tie_broken_by = models.CharField(max_length=50, blank=True)
    status = models.CharField(
        max_length=20, choices=ResultStatus.choices, default=ResultStatus.CALCULATED
    )
    calculated_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["rank", "-final_score"]
        constraints = [
            models.UniqueConstraint(fields=["season", "team"], name="uniq_result_per_team")
        ]

    def __str__(self) -> str:
        return f"{self.team.anonymous_code or self.team.name} — {self.final_score}"


class AwardType(models.TextChoices):
    """TZ FR-RES-007 nominatsiyalari."""

    CHAMPION = "champion", _("Competition Champion")
    BEST_MEMORANDUM = "best_memorandum", _("Best Memorandum")
    BEST_SPEAKER = "best_speaker", _("Best Oralist")
    CUSTOM = "custom", _("Custom Award")


class Award(BaseModel):
    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="awards")
    type = models.CharField(max_length=30, choices=AwardType.choices, default=AwardType.CUSTOM)
    title = models.CharField(max_length=255)
    team = models.ForeignKey(
        Team, null=True, blank=True, on_delete=models.SET_NULL, related_name="awards"
    )
    team_member = models.ForeignKey(
        TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="awards"
    )
    description = models.TextField(blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ["type", "title"]

    def __str__(self) -> str:
        return self.title

"""Read-side queries for the public + team-facing Case (Fabula) UI (TZ FR-CLA-001..005, §15.1)."""

from django.db.models import QuerySet

from apps.cases.models import CaseFile, Clarification, ClarificationBatch, ClarificationQuestion
from apps.competitions.models import Season
from apps.teams.models import Team


def published_case_files(season: Season) -> QuerySet[CaseFile]:
    """FR-CLA-001,005: e'lon qilingan Fabula fayllari — yakuniy versiya birinchi."""
    return CaseFile.objects.filter(season=season, published_at__isnull=False).order_by(
        "-is_final", "-published_at"
    )


def published_batches(season: Season) -> QuerySet[ClarificationBatch]:
    """FR-CLA-004: e'lon qilingan izohlar to'plamlari."""
    return ClarificationBatch.objects.filter(season=season, published_at__isnull=False).order_by(
        "-published_at"
    )


def published_clarifications(season: Season) -> QuerySet[Clarification]:
    """FR-CLA-004: e'lon qilingan rasmiy izohlar, to'plami bilan birga (join)."""
    return Clarification.objects.filter(season=season, published_at__isnull=False).select_related(
        "batch"
    )


def team_questions(team: Team) -> QuerySet[ClarificationQuestion]:
    """FR-CLA-002,003: faqat shu jamoaning o'z savollari — boshqalarniki ko'rinmaydi."""
    return ClarificationQuestion.objects.filter(team=team)

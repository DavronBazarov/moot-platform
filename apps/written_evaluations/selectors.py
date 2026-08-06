"""Read-only aggregation for the judge-facing written evaluation UI (TZ FR-WEV, §15.3)."""

from django.db.models import QuerySet

from apps.judges.models import JudgeProfile
from apps.written_evaluations.models import AssignmentStatus, WrittenAssignment


def judge_assignments(judge: JudgeProfile) -> QuerySet[WrittenAssignment]:
    """Written-evaluation assignments a judge may act on or has already completed.

    TZ security invariant #1: `memorandum__team` is joined ONLY so templates can
    read `anonymous_code` — the team's real name/institution must never reach a
    judge-facing template. Reassigned (no longer active) assignments are excluded;
    once reassigned, the memorandum is no longer this judge's to see.
    """
    return (
        WrittenAssignment.objects.filter(
            judge=judge,
            status__in=(AssignmentStatus.ASSIGNED, AssignmentStatus.COMPLETED),
        )
        .select_related("memorandum__team", "evaluation")
        .order_by("deadline", "-created_at")
    )

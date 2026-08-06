"""Read-only aggregation for the participant-facing oral rounds UI (TZ §15.2, §15.3).

TZ security invariant #1: `judge_rounds` joins `Team` only so templates can read
`anonymous_code` — the team's real name/institution must never reach a judge or
operator-facing template.
"""

from django.db.models import Q, QuerySet

from apps.judges.models import JudgeProfile
from apps.oral_rounds import services
from apps.oral_rounds.models import OralRound
from apps.teams.models import Team


def judge_rounds(judge: JudgeProfile) -> QuerySet[OralRound]:
    """Oral rounds where `judge` sits on the panel (TZ §15.3 "Oral Rounds")."""
    return (
        OralRound.objects.filter(judges__judge=judge)
        .select_related("stage", "claimant_team", "respondent_team", "venue")
        .distinct()
        .order_by("starts_at", "stage__order", "round_number")
    )


def team_rounds(team: Team) -> QuerySet[OralRound]:
    """`team`'s own rounds, on either the claimant or respondent side (TZ §15.2)."""
    return (
        OralRound.objects.filter(Q(claimant_team=team) | Q(respondent_team=team))
        .select_related("stage", "claimant_team", "respondent_team", "venue")
        .order_by("starts_at", "stage__order", "round_number")
    )


def round_state_json(oral_round: OralRound) -> dict:
    """Server-computed timer state for the operator page (FR-TIM-003, FR-TIM-004).

    Every value is derived from `services.elapsed_seconds` — the server clock,
    never a client-reported number — so a reload or a fresh poll always
    resynchronizes to the authoritative state.
    """
    segments = []
    for timer in oral_round.timers.all():
        elapsed = services.elapsed_seconds(timer)
        segments.append(
            {
                "segment": timer.segment,
                "segment_label": timer.get_segment_display(),
                "status": timer.status,
                "allocated_seconds": timer.allocated_seconds,
                "elapsed_seconds": elapsed,
                "remaining": max(0, timer.allocated_seconds - elapsed),
            }
        )
    return {"round_status": oral_round.status, "segments": segments}

"""Read-side queries for the team-facing memorandum UI (TZ FR-MEM-001..008, §15.2)."""

from typing import Any

from django.utils import timezone

from apps.competitions.selectors import get_season_deadline
from apps.memorandums.models import Memorandum, Side
from apps.memorandums.services import SIDE_DEADLINE
from apps.teams.models import Team


def get_memoranda_for(team: Team) -> dict[str, Memorandum | None]:
    """Return `team`'s memoranda for both sides, keyed by `Side` value.

    Never creates anything — unlike `services.get_or_create_memorandum`, this must
    stay safe to call when rendering the overview for a team that has not
    uploaded anything yet.
    """
    memoranda: dict[str, Memorandum | None] = dict.fromkeys(Side.values)
    versions = Memorandum.objects.filter(team=team).select_related("active_version")
    for memorandum in versions:
        memoranda[memorandum.side] = memorandum
    return memoranda


def deadline_info(team: Team, side: str) -> dict[str, Any]:
    """Deadline, lateness, and hours-remaining for `team`'s `side` memorandum."""
    deadline = get_season_deadline(team.season, SIDE_DEADLINE[Side(side)])
    now = timezone.now()
    hours_left = (deadline.ends_at - now).total_seconds() / 3600 if deadline else None
    return {
        "deadline": deadline,
        "is_past": bool(deadline and now > deadline.ends_at),
        "hours_left": hours_left,
    }

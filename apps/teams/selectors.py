"""Read-side queries for the team cabinet (TZ §15.2)."""

from apps.accounts.models import User
from apps.competitions.models import Season
from apps.teams.models import Team


def get_team_for(user: User, season: Season | None) -> Team | None:
    """Return `user`'s team application for `season`, or `None` if there is none.

    A representative has at most one team per season (`uniq_representative_per_season`
    constraint on `Team`), so this is safe to resolve with `.first()`.
    """
    if season is None:
        return None
    return (
        Team.objects.filter(representative_user=user, season=season)
        .select_related("institution", "coach")
        .prefetch_related("members")
        .first()
    )

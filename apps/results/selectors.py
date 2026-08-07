"""Read-only aggregation for public and team-facing results (TZ FR-RES-006,007).

SECURITY (TZ FR-RES-006, §10.15): `published_results`/`published_awards` are
the ONLY entry points the public results page may use. Both filter strictly
on `status=ResultStatus.PUBLISHED` / `is_published=True` inside the query
itself — a `calculated`/`under_review`/`approved` row (or an unpublished
award) can never reach a template through these functions, even if a future
caller forgets to filter again.
"""

from django.db.models import QuerySet

from apps.competitions.models import Season
from apps.results.models import Award, ResultStatus, TeamSeasonResult


def published_results(season: Season) -> QuerySet[TeamSeasonResult]:
    """Only `PUBLISHED` result rows for `season`, ranked (FR-RES-006)."""
    return (
        TeamSeasonResult.objects.filter(season=season, status=ResultStatus.PUBLISHED)
        .select_related("team", "team__institution")
        .order_by("rank", "-final_score")
    )


def published_awards(season: Season) -> QuerySet[Award]:
    """Only `is_published=True` awards for `season` (FR-RES-007)."""
    return (
        Award.objects.filter(season=season, is_published=True)
        .select_related("team", "team_member")
        .order_by("type", "title_uz")
    )

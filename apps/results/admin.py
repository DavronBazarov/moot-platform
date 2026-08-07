"""Read-mostly django-admin registrations for results (TZ FR-RES-001..007).

`TeamSeasonResult` is entirely computed by
`apps.results.services.calculate_season_results` / `set_results_status` — the
whole row is read-only here and no raw admin adds are allowed, matching
`apps.oral_rounds.admin`'s process-owned-model pattern. `Award` has no
service yet (plain CRUD via the management UI, like `RoundStage`/`Venue` in
`apps.oral_rounds.admin`) and stays fully editable.
"""

from django.contrib import admin

from apps.common.i18n_fields import translated_search_fields
from apps.results.models import Award, TeamSeasonResult


@admin.register(TeamSeasonResult)
class TeamSeasonResultAdmin(admin.ModelAdmin):
    list_display = ["team", "season", "rank", "final_score", "status", "wins"]
    list_filter = ["season", "status"]
    search_fields = ["team__name", "team__anonymous_code"]
    readonly_fields = [
        "season",
        "team",
        "written_raw",
        "written_percent",
        "oral_raw",
        "oral_percent",
        "penalty_points",
        "final_score",
        "wins",
        "rank",
        "tie_broken_by",
        "status",
        "calculated_at",
        "approved_at",
        "published_at",
    ]

    def has_add_permission(self, request) -> bool:
        return False


@admin.register(Award)
class AwardAdmin(admin.ModelAdmin):
    list_display = ["season", "type", "title_uz", "team", "team_member", "is_published"]
    list_filter = ["season", "type", "is_published"]
    # Every language column is searchable: an admin typing the Russian title
    # must find the row too.
    search_fields = [*translated_search_fields("title"), "team__name", "team__anonymous_code"]

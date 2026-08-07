"""Admin-facing forms for results management (TZ FR-RES-006,007).

New file — apps/results/{models,services,views,urls,selectors}.py (public +
team-facing results) are owned by another agent and are left untouched.
`TeamSeasonResult` has no admin form at all — every field on it is computed
by `apps.results.services.calculate_season_results`. `Award` has no service
(plain CRUD, mirroring `apps.oral_rounds.management_forms.StageForm`/
`VenueForm`) — best-memorandum/best-speaker "hints" are rendered read-only
next to this form by the view; the actual award selection stays manual
(team/team_member choice fields below), per the brief.
"""

from __future__ import annotations

from django import forms

from apps.common.i18n_fields import translated_field_names
from apps.competitions.forms import TailwindFormMixin
from apps.results.models import Award
from apps.teams.models import Team, TeamMember

TEXTAREA_ROWS_3 = {"rows": 3}


class AwardForm(TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = Award
        fields = [
            "type",
            *translated_field_names("title"),
            "team",
            "team_member",
            *translated_field_names("description"),
            "is_published",
        ]
        widgets = {
            name: forms.Textarea(attrs=TEXTAREA_ROWS_3)
            for name in translated_field_names("description")
        }

    def __init__(self, *args, season=None, **kwargs):
        super().__init__(*args, **kwargs)
        if season is not None:
            self.fields["team"].queryset = Team.objects.filter(season=season).order_by(
                "anonymous_code"
            )
            self.fields["team_member"].queryset = TeamMember.objects.filter(
                team__season=season, is_active=True
            ).order_by("team__anonymous_code", "last_name")
        self._apply_tailwind_widgets()

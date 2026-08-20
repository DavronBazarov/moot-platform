"""Admin-facing forms for oral-rounds management (TZ FR-RND-001..006, FR-OEV-003,004).

New file — apps/oral_rounds/{models,services,views,urls,selectors}.py and
templates/oral_rounds/ (participant side) are owned by another agent and are
left untouched. Domain rules that require cross-record checks (pairing
generation, judge conflicts/workload, finalization) stay in
`apps.oral_rounds.services`, the single source of truth — these forms only
shape the raw admin input. `season` is intentionally excluded from
`StageForm`/`VenueForm`: the management view assigns it from the currently
selected season, the same way `apps.cases.management_forms.ClarificationForm`
leaves `season`/`batch` to the view.
"""

from __future__ import annotations

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.competitions.forms import TailwindFormMixin
from apps.oral_rounds.models import OralRound, RoundStage, Venue
from apps.teams.models import Team, TeamStatus

TEXTAREA_ROWS_3 = {"rows": 3}
DATETIME_LOCAL_ATTRS = {"type": "datetime-local"}


class StageForm(TailwindFormMixin, forms.ModelForm):
    """FR-RND-001: stage metadata. FR-RND-006: `judge_count` must be odd."""

    class Meta:
        model = RoundStage
        fields = ["name", "order", "type", "pairing_method", "judge_count", "advances_count"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()

    def clean_judge_count(self):
        judge_count = self.cleaned_data["judge_count"]
        if judge_count % 2 == 0:
            raise forms.ValidationError("Judge count per round must be odd (FR-RND-006).")
        return judge_count


class VenueForm(TailwindFormMixin, forms.ModelForm):
    """FR-RND-005: venue metadata (external video-call link for online/hybrid)."""

    class Meta:
        model = Venue
        fields = ["name", "room", "type", "meeting_url", "notes"]
        widgets = {"notes": forms.Textarea(attrs=TEXTAREA_ROWS_3)}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class RoundScheduleForm(TailwindFormMixin, forms.ModelForm):
    """Schedule fields on an existing round (starts_at, venue, round_number)."""

    class Meta:
        model = OralRound
        fields = ["round_number", "starts_at", "venue"]
        widgets = {"starts_at": forms.DateTimeInput(attrs=DATETIME_LOCAL_ATTRS)}

    def __init__(self, *args, season=None, **kwargs):
        super().__init__(*args, **kwargs)
        if season is not None:
            self.fields["venue"].queryset = Venue.objects.filter(season=season).order_by("name")
        self._apply_tailwind_widgets()


class RoundCreateForm(TailwindFormMixin, forms.ModelForm):
    """Manual round creation (FR-RND-001 manual pairing method).

    `stage`/`claimant_team`/`respondent_team` choices are restricted to the
    given season — never another season's stages or unapproved teams.
    """

    class Meta:
        model = OralRound
        fields = ["stage", "round_number", "claimant_team", "respondent_team"]

    def __init__(self, *args, season=None, **kwargs):
        super().__init__(*args, **kwargs)
        if season is not None:
            self.fields["stage"].queryset = RoundStage.objects.filter(season=season).order_by(
                "order"
            )
            team_qs = Team.objects.filter(season=season, status=TeamStatus.APPROVED).order_by(
                "anonymous_code"
            )
            self.fields["claimant_team"].queryset = team_qs
            self.fields["respondent_team"].queryset = team_qs
        self._apply_tailwind_widgets()

    def clean(self):
        cleaned = super().clean()
        claimant = cleaned.get("claimant_team")
        respondent = cleaned.get("respondent_team")
        if claimant and respondent and claimant.pk == respondent.pk:
            raise forms.ValidationError("Claimant and respondent must be different teams.")
        return cleaned


class SeedPairingForm(TailwindFormMixin, forms.Form):
    """FR-RND-003: ranked order pasted as anonymous codes, one per line, best seed first.

    Resolving codes to teams (and rejecting unknown codes) is the view's job —
    this form only splits and trims the raw textarea input.
    """

    ranked_codes = forms.CharField(
        label=_("Ranked team codes (one per line, best seed first)"),
        widget=forms.Textarea(
            attrs={"rows": 8, "placeholder": "IDL-2026-A0001\nIDL-2026-A0002\n..."}
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()

    def clean_ranked_codes(self):
        raw = self.cleaned_data["ranked_codes"]
        codes = [line.strip() for line in raw.splitlines() if line.strip()]
        if len(codes) < 2:
            raise forms.ValidationError("Enter at least two team codes.")
        return codes


class FinalizeRoundForm(TailwindFormMixin, forms.Form):
    """FR-OEV-004: optional explicit winner override; blank defers to the system suggestion."""

    winner = forms.ModelChoiceField(
        queryset=Team.objects.none(),
        required=False,
        label=_("Winner (optional override)"),
        empty_label=_("— use suggested winner —"),
    )

    def __init__(self, *args, oral_round=None, **kwargs):
        super().__init__(*args, **kwargs)
        if oral_round is not None:
            self.fields["winner"].queryset = Team.objects.filter(
                pk__in=[oral_round.claimant_team_id, oral_round.respondent_team_id]
            )
        self._apply_tailwind_widgets()

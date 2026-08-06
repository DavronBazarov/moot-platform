"""Forms for the judge-facing oral evaluation UI (TZ FR-OEV-001,002).

Score *range* is enforced here for fast feedback; `apps.oral_rounds.services.
submit_oral_evaluation` re-validates everything server-side (range, step, "all
5 criteria required") before it ever touches the database — this form must
never be the only line of defense.
"""

from typing import Any

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.oral_rounds.models import ORAL_CRITERIA_MAX
from apps.teams.models import TeamMember

INPUT_CLASSES = (
    "w-full rounded-md border border-slate-300 px-3 py-2 text-sm "
    "focus:border-slate-500 focus:outline-none"
)
CHECKBOX_CLASSES = "mt-0.5 h-4 w-4 rounded border-slate-300 text-slate-900 focus:ring-slate-500"

# TZ FR-OEV-001 mezonlar — model field order.
CRITERION_LABELS = {
    "legal_knowledge_score": _("Legal knowledge & depth of argumentation"),
    "answers_score": _("Answers to questions"),
    "advocacy_score": _("Advocacy skill & time management"),
    "rebuttal_score": _("Rebuttal"),
    "etiquette_score": _("Courtroom etiquette"),
}


class OralEvaluationForm(forms.Form):
    """5 criteria x 15 (TZ FR-OEV-001) + comments.

    Unlike written evaluations, oral evaluations have no draft state —
    `services.submit_oral_evaluation` requires all 5 scores on every call — so
    every criterion field here is required, not optional.
    """

    comments = forms.CharField(
        required=False,
        label=_("Comments"),
        widget=forms.Textarea(attrs={"rows": 4, "class": INPUT_CLASSES}),
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for field_name, max_value in ORAL_CRITERIA_MAX.items():
            self.fields[field_name] = forms.DecimalField(
                required=True,
                min_value=0,
                max_value=max_value,
                label=f"{CRITERION_LABELS[field_name]} / {max_value}",
                widget=forms.NumberInput(
                    attrs={
                        "step": "0.5",
                        "min": "0",
                        "max": str(max_value),
                        "data-max": str(max_value),
                        "class": f"criterion-input {INPUT_CLASSES}",
                    }
                ),
            )
        self.order_fields([*ORAL_CRITERIA_MAX, "comments"])

    def scores(self) -> dict[str, Any]:
        """The 5 criterion values, ready for `services.submit_oral_evaluation`."""
        return {field: self.cleaned_data.get(field) for field in ORAL_CRITERIA_MAX}


class SpeakerScoreForm(forms.Form):
    """One row per active team member (TZ FR-OEV-002 — best-speaker scoring).

    `team_member` is a hidden `ModelChoiceField` scoped to the evaluated team's
    own members only (via `members_queryset`, set per-instance in the view), so
    a tampered POST can never attach a score to a member of a different team —
    `services.submit_oral_evaluation` also re-checks this server-side.
    """

    team_member = forms.ModelChoiceField(
        queryset=TeamMember.objects.none(), widget=forms.HiddenInput
    )
    score = forms.DecimalField(
        required=False,
        min_value=0,
        max_digits=5,
        decimal_places=2,
        widget=forms.NumberInput(attrs={"step": "0.5", "min": "0", "class": INPUT_CLASSES}),
    )
    notes = forms.CharField(
        required=False,
        max_length=255,
        widget=forms.TextInput(attrs={"class": INPUT_CLASSES}),
    )
    eligible = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={"class": CHECKBOX_CLASSES}),
    )

    def __init__(self, *args: Any, members_queryset: Any = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        if members_queryset is not None:
            self.fields["team_member"].queryset = members_queryset


SpeakerScoreFormSet = forms.formset_factory(SpeakerScoreForm, extra=0)

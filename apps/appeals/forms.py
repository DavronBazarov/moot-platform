"""Forms for the team-facing appeals UI (TZ FR-APL-001,002,005, §15.2).

Field-level validation here stays minimal (required-ness, widget styling). The
approved-team check and appeal creation itself are owned by
`apps.appeals.services.submit_appeal`, per the layering rule in CLAUDE.md.
Evidence files are handled separately by the view via `request.FILES.getlist`
(a plain `<input type="file" multiple>`, not a bound field here — Django's
`FileField` cannot bind more than one file to a single form field).
"""

from typing import Any

from django.db.models import QuerySet
from django.forms import CharField, Form, ModelChoiceField, Select, Textarea
from django.utils.translation import gettext_lazy as _

from apps.oral_rounds.models import OralRound

INPUT_CLASSES = (
    "w-full rounded-md border border-slate-300 px-3 py-2 text-sm "
    "focus:border-slate-500 focus:outline-none"
)


def _style(fields) -> None:
    """Apply the project's Tailwind input styling to every widget in `fields`."""
    for field in fields.values():
        field.widget.attrs.setdefault("class", INPUT_CLASSES)


class RoundChoiceField(ModelChoiceField):
    """Labels an `OralRound` by stage + round number (own team's rounds only)."""

    def label_from_instance(self, obj: OralRound) -> str:
        return _("%(stage)s — Round %(number)s") % {
            "stage": obj.stage.name,
            "number": obj.round_number,
        }


class AppealForm(Form):
    """FR-APL-001,002: description (required) + optional requested action/round."""

    description = CharField(
        required=True,
        label=_("Description"),
        widget=Textarea(attrs={"rows": 5}),
        help_text=_("Describe the rule violation or irregularity you are reporting."),
    )
    requested_action = CharField(
        required=False,
        label=_("Requested action"),
        widget=Textarea(attrs={"rows": 3}),
    )
    related_round = RoundChoiceField(
        queryset=OralRound.objects.none(),
        required=False,
        label=_("Related round (optional)"),
        widget=Select,
    )

    def __init__(
        self, *args: Any, rounds_queryset: QuerySet[OralRound] | None = None, **kwargs: Any
    ) -> None:
        super().__init__(*args, **kwargs)
        if rounds_queryset is not None:
            self.fields["related_round"].queryset = rounds_queryset
        _style(self.fields)

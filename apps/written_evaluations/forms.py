"""Forms for the judge-facing written evaluation UI (TZ FR-WEV-001..004).

Score validation (range, step, "all required on submit") is owned by
`apps.written_evaluations.services.save_evaluation` — this form only collects
and type-checks the POSTed values, it never rejects an incomplete draft.
"""

from typing import Any

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.written_evaluations.models import CRITERIA_MAX

INPUT_CLASSES = (
    "w-full rounded-md border border-slate-300 px-3 py-2 text-sm "
    "focus:border-slate-500 focus:outline-none"
)
CHECKBOX_CLASSES = "mt-0.5 h-4 w-4 rounded border-slate-300 text-slate-900 focus:ring-slate-500"

CRITERION_LABELS = {
    "legal_analysis_score": _("Legal analysis"),
    "facts_score": _("Facts"),
    "sources_score": _("Sources"),
    "structure_score": _("Structure"),
    "formatting_score": _("Formatting"),
}


class EvaluationForm(forms.Form):
    """One field per scoring criterion (TZ FR-WEV-002) plus comments and the
    anonymity-violation flag (FR-WEV-003).
    """

    comments = forms.CharField(
        required=False,
        label=_("Comments"),
        widget=forms.Textarea(attrs={"rows": 5, "class": INPUT_CLASSES}),
    )
    anonymity_violation_flag = forms.BooleanField(
        required=False,
        label=_("The document reveals the team's identity"),
        widget=forms.CheckboxInput(attrs={"class": CHECKBOX_CLASSES}),
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for field_name, max_value in CRITERIA_MAX.items():
            self.fields[field_name] = forms.DecimalField(
                required=False,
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
        self.order_fields([*CRITERIA_MAX, "comments", "anonymity_violation_flag"])

    def scores(self) -> dict[str, Any]:
        """The 5 criterion values as a `{field: Decimal | None}` dict, ready for
        `services.save_evaluation`.
        """
        return {field: self.cleaned_data.get(field) for field in CRITERIA_MAX}

"""Forms for the team-facing Case (Fabula) UI (TZ FR-CLA-002)."""

from django import forms
from django.utils.translation import gettext_lazy as _

TEXTAREA_CLASSES = (
    "w-full rounded-md border border-slate-300 px-3 py-2 text-sm "
    "focus:border-slate-500 focus:outline-none"
)


class QuestionForm(forms.Form):
    """FR-CLA-002: clarification question submission (team cabinet).

    Validation of *who* may submit (approved team, within deadline) happens
    server-side in `apps.cases.services.submit_question` — this form only checks
    that the question text itself is present.
    """

    question = forms.CharField(
        label=_("Your question"),
        max_length=5000,
        widget=forms.Textarea(attrs={"rows": 5, "class": TEXTAREA_CLASSES}),
    )

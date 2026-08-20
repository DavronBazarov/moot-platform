"""Plain (non-model) forms for admin assignment/monitoring actions
(TZ FR-ASG-002..004, FR-WEV-004..006, PLAN task 62).

New file — apps/written_evaluations/{models,services,views,urls,forms,
selectors,file_urls,file_views,tasks}.py are owned by other agents and are
left untouched. Domain rules (e.g. "a reassignment needs a reason", "only a
submitted evaluation can be reopened") stay in
`apps.written_evaluations.services`, which is the single source of truth —
these forms only shape the raw input.
"""

from __future__ import annotations

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.competitions.forms import TailwindFormMixin
from apps.judges.models import JudgeProfile, JudgeStatus

TEXTAREA_ROWS_3 = {"rows": 3}


class JudgeChoiceField(forms.ModelChoiceField):
    """Labels each option by name/phone (+ organization, when known) — never a
    team/institution name reaches this dropdown, so anonymity isn't at risk
    either way, but the judge picker still needs a human-readable label."""

    def label_from_instance(self, obj: JudgeProfile) -> str:
        if obj.organization:
            return f"{obj.user.display_name} — {obj.organization}"
        return obj.user.display_name


class ReassignForm(TailwindFormMixin, forms.Form):
    """FR-ASG-003: manual reassignment — reason emptiness and conflict/duplicate
    checks are enforced by `services.reassign`, not here."""

    judge = JudgeChoiceField(
        label=_("New judge"),
        queryset=JudgeProfile.objects.filter(status=JudgeStatus.APPROVED)
        .select_related("user")
        .order_by("user__phone"),
    )
    reason = forms.CharField(label=_("Reason"), widget=forms.Textarea(attrs=TEXTAREA_ROWS_3))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class ReopenForm(TailwindFormMixin, forms.Form):
    """FR-WEV-004: reason emptiness is enforced by `services.reopen_evaluation`."""

    reason = forms.CharField(label=_("Reason"), widget=forms.Textarea(attrs=TEXTAREA_ROWS_3))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()

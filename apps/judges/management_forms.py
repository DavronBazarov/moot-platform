"""Plain (non-model) forms for admin judge-review actions (TZ FR-JUD-002..004).

New file — apps/judges/{models,services,views,urls,file_urls,file_views}.py are
owned by another agent and are left untouched. Domain rules (e.g. "a rejection
needs a reason") stay in apps.judges.services, which is the single source of
truth — these forms only shape the raw input.
"""

from __future__ import annotations

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.competitions.forms import TailwindFormMixin

TEXTAREA_ROWS_3 = {"rows": 3}
TEXTAREA_ROWS_2 = {"rows": 2}

MIN_WORKLOAD = 0
MAX_WORKLOAD = 50


class RejectJudgeForm(TailwindFormMixin, forms.Form):
    reason = forms.CharField(
        label=_("Rejection reason"), widget=forms.Textarea(attrs=TEXTAREA_ROWS_3)
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class SuspendJudgeForm(TailwindFormMixin, forms.Form):
    reason = forms.CharField(
        label=_("Suspension reason"), widget=forms.Textarea(attrs=TEXTAREA_ROWS_3)
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class ReinstateJudgeForm(TailwindFormMixin, forms.Form):
    reason = forms.CharField(
        label=_("Reinstatement note"), widget=forms.Textarea(attrs=TEXTAREA_ROWS_2), required=False
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class WorkloadForm(TailwindFormMixin, forms.Form):
    """FR-JUD-003: assignment limits, both bounded 0-50."""

    max_written_assignments = forms.IntegerField(
        label=_("Max written assignments"),
        min_value=MIN_WORKLOAD,
        max_value=MAX_WORKLOAD,
        widget=forms.NumberInput(attrs={"min": MIN_WORKLOAD, "max": MAX_WORKLOAD}),
    )
    max_oral_rounds = forms.IntegerField(
        label=_("Max oral rounds"),
        min_value=MIN_WORKLOAD,
        max_value=MAX_WORKLOAD,
        widget=forms.NumberInput(attrs={"min": MIN_WORKLOAD, "max": MAX_WORKLOAD}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()

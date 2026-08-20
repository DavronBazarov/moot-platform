"""Plain (non-model) forms for admin memorandum-monitoring actions
(TZ FR-MEM-005..009, BR-PEN-002, §23).

New file — apps/memorandums/{models,services,forms,views,urls,file_urls,
file_views,tasks}.py are owned by another agent and are left untouched.
Domain rules (e.g. "a penalty override needs a reason") stay in
apps.memorandums.services, which is the single source of truth — these forms
only shape the raw input.
"""

from __future__ import annotations

from decimal import Decimal

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.competitions.forms import TailwindFormMixin
from apps.competitions.models import DeadlineType, Season
from apps.memorandums.models import AnonymityStatus

TEXTAREA_ROWS_3 = {"rows": 3}
DATETIME_LOCAL_ATTRS = {"type": "datetime-local"}
# Django's default DATETIME_INPUT_FORMATS doesn't include the ISO "T" separator
# that HTML5 `datetime-local` inputs submit, so it's listed explicitly here.
DATETIME_LOCAL_INPUT_FORMATS = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"]


class PenaltyOverrideForm(TailwindFormMixin, forms.Form):
    """Reason emptiness is enforced by `services.override_penalty`, not here."""

    points = forms.DecimalField(
        label=_("Penalty points"), max_digits=6, decimal_places=2, min_value=Decimal("0")
    )
    reason = forms.CharField(label=_("Reason"), widget=forms.Textarea(attrs=TEXTAREA_ROWS_3))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class LateExceptionForm(TailwindFormMixin, forms.Form):
    reason = forms.CharField(
        label=_("Exception reason"), widget=forms.Textarea(attrs=TEXTAREA_ROWS_3)
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class AnonymityStatusForm(TailwindFormMixin, forms.Form):
    status = forms.ChoiceField(
        label=_("Anonymity status"),
        choices=[
            (AnonymityStatus.PASSED, _("Passed")),
            (AnonymityStatus.FLAGGED, _("Flagged for Review")),
        ],
    )
    reason = forms.CharField(
        label=_("Reason"), widget=forms.Textarea(attrs=TEXTAREA_ROWS_3), required=False
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class DeadlineExtensionForm(TailwindFormMixin, forms.Form):
    """FR-MEM-009: outage-mode deadline extension for ALL approved teams at once."""

    season = forms.ModelChoiceField(label=_("Season"), queryset=Season.objects.order_by("-year"))
    deadline_type = forms.ChoiceField(label=_("Deadline"), choices=DeadlineType.choices)
    new_ends_at = forms.DateTimeField(
        label=_("New deadline (ends at)"),
        input_formats=DATETIME_LOCAL_INPUT_FORMATS,
        widget=forms.DateTimeInput(attrs=DATETIME_LOCAL_ATTRS),
    )
    reason = forms.CharField(label=_("Reason"), widget=forms.Textarea(attrs=TEXTAREA_ROWS_3))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()

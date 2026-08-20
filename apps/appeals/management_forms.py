"""Plain (non-model) forms for admin appeal-review actions (TZ FR-APL-003..005).

New file — apps/appeals/{models,services,forms,views,urls}.py are owned by
another agent (team-facing appeal submission) and are left untouched. Domain
rules (state-machine transitions, "a decision needs text for satisfied/
rejected", "a penalty needs a reason") stay in apps.appeals.services, the
single source of truth — these forms only shape the raw admin input.
"""

from __future__ import annotations

from decimal import Decimal

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.appeals.models import PenaltyType
from apps.competitions.forms import TailwindFormMixin

TEXTAREA_ROWS_3 = {"rows": 3}


class PenaltyForm(TailwindFormMixin, forms.Form):
    """FR-APL-004: points/type/reason. Positivity + reason emptiness are
    re-validated by `apps.appeals.services.apply_penalty`, not here."""

    points = forms.DecimalField(
        label=_("Points"), max_digits=6, decimal_places=2, min_value=Decimal("0.01")
    )
    type = forms.ChoiceField(label=_("Type"), choices=PenaltyType.choices)
    reason = forms.CharField(label=_("Reason"), widget=forms.Textarea(attrs=TEXTAREA_ROWS_3))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class PenaltyDeactivateForm(TailwindFormMixin, forms.Form):
    reason = forms.CharField(label=_("Reason"), widget=forms.Textarea(attrs=TEXTAREA_ROWS_3))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()

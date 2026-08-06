"""Plain (non-model) forms for admin team-review actions (TZ FR-TEAM-007..010).

New file — apps/teams/forms.py (public forms), models.py, services.py, views.py
and urls.py are owned by another agent and are left untouched. Domain rules
(e.g. "an anonymous code override needs a reason") stay in apps.teams.services,
which is the single source of truth — these forms only shape the raw input.
"""

from __future__ import annotations

from django import forms

from apps.competitions.forms import TailwindFormMixin
from apps.teams.models import ChangeRequestStatus

TEXTAREA_ROWS_3 = {"rows": 3}
TEXTAREA_ROWS_2 = {"rows": 2}


class ReturnForCorrectionForm(TailwindFormMixin, forms.Form):
    comment = forms.CharField(
        label="Comment for the team", widget=forms.Textarea(attrs=TEXTAREA_ROWS_3)
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class RejectTeamForm(TailwindFormMixin, forms.Form):
    reason = forms.CharField(label="Rejection reason", widget=forms.Textarea(attrs=TEXTAREA_ROWS_3))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class DisqualifyTeamForm(TailwindFormMixin, forms.Form):
    reason = forms.CharField(
        label="Disqualification reason", widget=forms.Textarea(attrs=TEXTAREA_ROWS_3)
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class WithdrawTeamForm(TailwindFormMixin, forms.Form):
    reason = forms.CharField(
        label="Withdrawal reason", widget=forms.Textarea(attrs=TEXTAREA_ROWS_2), required=False
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class OverrideCodeForm(TailwindFormMixin, forms.Form):
    """Reason emptiness is enforced by `services.override_anonymous_code`, not here."""

    new_code = forms.CharField(label="New code", max_length=20)
    reason = forms.CharField(
        label="Reason", widget=forms.Textarea(attrs=TEXTAREA_ROWS_2), required=False
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class ChangeRequestDecisionForm(TailwindFormMixin, forms.Form):
    status = forms.ChoiceField(
        choices=[
            (ChangeRequestStatus.APPROVED, "Approve"),
            (ChangeRequestStatus.REJECTED, "Reject"),
        ]
    )
    admin_comment = forms.CharField(
        label="Comment", widget=forms.Textarea(attrs=TEXTAREA_ROWS_3), required=False
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()

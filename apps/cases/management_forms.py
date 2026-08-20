"""Admin-facing forms for case/fabula & clarifications management (TZ FR-CLA-001..005).

New file — apps/cases/services.py and models.py are owned by another agent and
are left untouched. Domain rules (transition checks, "cannot publish an empty
batch", etc.) stay in apps.cases.services, the single source of truth — these
forms only shape the raw input.
"""

from __future__ import annotations

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.cases.models import (
    CaseFile,
    Clarification,
    ClarificationBatch,
    ClarificationQuestion,
    QuestionStatus,
)
from apps.competitions.forms import TailwindFormMixin

TEXTAREA_ROWS_2 = {"rows": 2}
TEXTAREA_ROWS_3 = {"rows": 3}


class CaseFileForm(TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = CaseFile
        fields = ["season", "title", "version", "language", "description", "file", "is_final"]
        widgets = {"description": forms.Textarea(attrs=TEXTAREA_ROWS_3)}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class ClarificationBatchForm(TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = ClarificationBatch
        fields = ["season", "title", "file"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class AcceptedQuestionChoiceField(forms.ModelChoiceField):
    """Choices labelled by team anonymous_code (fallback name) + question excerpt."""

    def label_from_instance(self, obj: ClarificationQuestion) -> str:
        code = obj.team.anonymous_code or obj.team.name
        text = obj.question.strip()
        excerpt = text if len(text) <= 60 else f"{text[:60]}…"
        return f"{code} — {excerpt}"


class ClarificationForm(TailwindFormMixin, forms.ModelForm):
    """`season` and `batch` are set by the view, not exposed here.

    `question` choices are restricted to ACCEPTED questions of the batch's
    season (passed in as `season` on init) — never other seasons' questions.
    """

    question = AcceptedQuestionChoiceField(
        queryset=ClarificationQuestion.objects.none(),
        required=False,
        label=_("Link to accepted question (optional)"),
        empty_label=_("— not linked —"),
    )

    class Meta:
        model = Clarification
        fields = ["question", "public_question", "answer", "display_order"]
        widgets = {
            "public_question": forms.Textarea(attrs=TEXTAREA_ROWS_3),
            "answer": forms.Textarea(attrs=TEXTAREA_ROWS_3),
        }

    def __init__(self, *args, season=None, **kwargs):
        super().__init__(*args, **kwargs)
        if season is not None:
            self.fields["question"].queryset = ClarificationQuestion.objects.filter(
                season=season, status=QuestionStatus.ACCEPTED
            ).select_related("team")
        self._apply_tailwind_widgets()


class QuestionStatusForm(TailwindFormMixin, forms.Form):
    """Target status + optional note for a single-question review action.

    The allowed transition itself is enforced by
    `apps.cases.services.set_question_status` (QUESTION_TRANSITIONS) — this
    form only carries the raw admin input.
    """

    status = forms.ChoiceField(choices=QuestionStatus.choices, label=_("New status"))
    note = forms.CharField(
        label=_("Admin note"), widget=forms.Textarea(attrs=TEXTAREA_ROWS_2), required=False
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()

"""HTTP views for the public + team-facing Case (Fabula) UI (TZ FR-CLA-001..005, §15.1, §15.2).

Business logic (deadline/status enforcement) lives in `apps.cases.services` — views
only orchestrate requests/responses and call into it. Read-only aggregation lives in
`apps.cases.selectors`.
"""

from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import TemplateView

from apps.cases import services
from apps.cases.forms import QuestionForm
from apps.cases.models import ClarificationQuestion, QuestionStatus
from apps.cases.selectors import (
    published_batches,
    published_case_files,
    published_clarifications,
    team_questions,
)
from apps.competitions.models import DeadlineType, Season
from apps.competitions.selectors import get_current_season, get_season_deadline
from apps.teams.selectors import get_team_for
from apps.teams.views import RepresentativeRequiredMixin

QUESTION_STATUS_BADGE_CLASSES = {
    QuestionStatus.SUBMITTED: "border-blue-300 bg-blue-50 text-blue-800",
    QuestionStatus.UNDER_REVIEW: "border-amber-300 bg-amber-50 text-amber-800",
    QuestionStatus.ACCEPTED: "border-green-300 bg-green-50 text-green-800",
    QuestionStatus.REJECTED: "border-red-300 bg-red-50 text-red-800",
    QuestionStatus.INCLUDED: "border-slate-300 bg-slate-100 text-slate-700",
}
DEFAULT_QUESTION_BADGE_CLASS = "border-slate-300 bg-slate-50 text-slate-700"


# -- Public: Case (Fabula) --------------------------------------------------------


class CasePageView(TemplateView):
    """`/case/` — FR-CLA-001,005: published case files for the current season."""

    template_name = "cases/case.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season = get_current_season()
        context["season"] = season
        context["case_files"] = list(published_case_files(season)) if season else []
        return context


# -- Public: Clarifications --------------------------------------------------------


class ClarificationsView(TemplateView):
    """`/clarifications/` — FR-CLA-004: published clarification batches + Q&A."""

    template_name = "cases/clarifications.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season = get_current_season()
        context["season"] = season
        context["batch_groups"] = _batch_groups(season) if season else []
        return context


def _batch_groups(season: Season) -> list[dict[str, Any]]:
    by_batch: dict[Any, list] = {}
    for clarification in published_clarifications(season):
        by_batch.setdefault(clarification.batch_id, []).append(clarification)
    return [
        {"batch": batch, "clarifications": by_batch.get(batch.id, [])}
        for batch in published_batches(season)
    ]


# -- Team cabinet: clarification questions -----------------------------------------


def _question_rows(questions: list[ClarificationQuestion]) -> list[dict[str, Any]]:
    return [
        {
            "question": question,
            "badge_class": QUESTION_STATUS_BADGE_CLASSES.get(
                question.status, DEFAULT_QUESTION_BADGE_CLASS
            ),
            "status_label": question.get_status_display(),
        }
        for question in questions
    ]


class QuestionsView(RepresentativeRequiredMixin, View):
    """`/team/questions/` — FR-CLA-002,003: own question history + submission form."""

    template_name = "cases/questions.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._representative_guard(request)
        if guard is not None:
            return guard
        self.season = get_current_season()
        self.team = get_team_for(request.user, self.season) if self.season else None
        if self.team is None:
            messages.info(request, _("Create your team application first."))
            return redirect("teams:apply")
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        return self._render(QuestionForm())

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = QuestionForm(request.POST)
        if form.is_valid():
            try:
                services.submit_question(self.team, form.cleaned_data["question"], request=request)
            except ValidationError as exc:
                for message in exc.messages:
                    form.add_error(None, message)
            else:
                messages.success(request, _("Question submitted."))
                return redirect("cases:questions")
        return self._render(form)

    def _render(self, form: QuestionForm) -> HttpResponse:
        deadline = get_season_deadline(self.season, DeadlineType.CLARIFICATION_QUESTIONS)
        deadline_closed = bool(deadline and deadline.ends_at < timezone.now())
        context = {
            "team": self.team,
            "season": self.season,
            "form": form,
            "question_rows": _question_rows(list(team_questions(self.team))),
            "deadline": deadline,
            "deadline_closed": deadline_closed,
        }
        return render(self.request, self.template_name, context)

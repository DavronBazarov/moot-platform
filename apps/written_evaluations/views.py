"""HTTP views for the judge-facing written evaluation UI (TZ FR-WEV-001..004, §15.3).

Business logic (score validation, locking on submit, audit trail) lives in
`apps.written_evaluations.services.save_evaluation` — views only orchestrate
the request/response cycle and call into it. Read-only aggregation lives in
`apps.written_evaluations.selectors`.

CRITICAL (TZ FR-WEV-001, §18.3): these templates must NEVER render the team's
real name or institution — only `memorandum.team.anonymous_code`.
"""

from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import TemplateView

from apps.common.badges import badge
from apps.judges.views import JudgeRequiredMixin
from apps.written_evaluations import services
from apps.written_evaluations.forms import EvaluationForm
from apps.written_evaluations.models import CRITERIA_MAX, AssignmentStatus, WrittenAssignment
from apps.written_evaluations.selectors import judge_assignments

# Stable internal codes — NOT translated. These are used as dict keys, so they
# must not be `gettext_lazy` proxies: Django's lazy proxy recomputes __hash__
# from the currently-active language on every access (it's not memoized), so a
# dict built at module-import time with lazy-translated keys would raise
# KeyError for any request whose active language differs from the one that
# was active at import time. The user-facing label lives in STATUS_LABELS.
STATUS_IN_PROGRESS = "in_progress"
STATUS_DRAFT_SAVED = "draft_saved"
STATUS_SUBMITTED = "submitted"

STATUS_LABELS = {
    STATUS_IN_PROGRESS: _("In progress"),
    STATUS_DRAFT_SAVED: _("Draft saved"),
    STATUS_SUBMITTED: _("Submitted"),
}

STATUS_BADGE_CLASSES = {
    STATUS_IN_PROGRESS: badge("gray"),
    STATUS_DRAFT_SAVED: badge("amber"),
    STATUS_SUBMITTED: badge("green"),
}


def _evaluation_status_label(assignment: WrittenAssignment) -> str:
    evaluation = getattr(assignment, "evaluation", None)
    if evaluation is not None and evaluation.is_submitted:
        return STATUS_SUBMITTED
    if evaluation is not None and evaluation.draft_saved_at is not None:
        return STATUS_DRAFT_SAVED
    return STATUS_IN_PROGRESS


class AssignmentsListView(JudgeRequiredMixin, TemplateView):
    """`/judge/assignments/` — every written-evaluation assignment for this judge."""

    template_name = "written_evaluations/assignments_list.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        rows = []
        for assignment in judge_assignments(self.profile):
            status_code = _evaluation_status_label(assignment)
            rows.append(
                {
                    "assignment": assignment,
                    "status_label": STATUS_LABELS[status_code],
                    "status_badge_class": STATUS_BADGE_CLASSES[status_code],
                }
            )
        context["rows"] = rows
        return context


class EvaluationView(JudgeRequiredMixin, View):
    """`/judge/assignments/<uuid:pk>/` — the evaluation form for one assignment.

    Only the assignment's own judge may open it (404 for anyone else's pk, so a
    guessed UUID never leaks whether it exists — TZ security invariant #3).
    Once the evaluation is submitted, the page becomes a read-only summary; only
    an admin re-open (`services.reopen_evaluation`, outside this app) unlocks it.
    """

    template_name = "written_evaluations/evaluate.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._judge_guard(request)
        if guard is not None:
            return guard
        self.assignment = get_object_or_404(
            WrittenAssignment.objects.select_related(
                "memorandum__team", "memorandum__active_version", "evaluation"
            ),
            pk=kwargs["pk"],
            judge=self.profile,
        )
        if self.assignment.status == AssignmentStatus.REASSIGNED:
            # No longer this judge's memorandum to see.
            raise Http404
        self.evaluation = getattr(self.assignment, "evaluation", None)
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if self.evaluation is not None and self.evaluation.is_submitted:
            return self._render_readonly()
        initial = {}
        if self.evaluation is not None:
            initial = {
                "legal_analysis_score": self.evaluation.legal_analysis_score,
                "facts_score": self.evaluation.facts_score,
                "sources_score": self.evaluation.sources_score,
                "structure_score": self.evaluation.structure_score,
                "formatting_score": self.evaluation.formatting_score,
                "comments": self.evaluation.comments,
                "anonymity_violation_flag": self.evaluation.anonymity_violation_flag,
            }
        form = EvaluationForm(initial=initial)
        return self._render_form(form)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if self.evaluation is not None and self.evaluation.is_submitted:
            messages.warning(
                request,
                gettext(
                    "This evaluation is already submitted and can no longer be changed. "
                    "Ask the organizers to reopen it."
                ),
            )
            return self._render_readonly()

        action = request.POST.get("action")
        form = EvaluationForm(request.POST)
        if not form.is_valid():
            messages.error(request, gettext("Evaluation not saved — check the highlighted fields."))
            return self._render_form(form)

        try:
            services.save_evaluation(
                self.assignment,
                form.scores(),
                form.cleaned_data.get("comments", ""),
                actor=request.user,
                submit=action == "submit",
                anonymity_violation=form.cleaned_data.get("anonymity_violation_flag", False),
                request=request,
            )
        except ValidationError as exc:
            for message in exc.messages:
                messages.error(request, message)
            return self._render_form(form)

        messages.success(
            request,
            gettext("Evaluation submitted.") if action == "submit" else gettext("Draft saved."),
        )
        return redirect("written_evaluations:evaluate", pk=self.assignment.pk)

    def _render_form(self, form: EvaluationForm) -> HttpResponse:
        return render(
            self.request,
            self.template_name,
            {"assignment": self.assignment, "form": form, "criteria_max": CRITERIA_MAX},
        )

    def _render_readonly(self) -> HttpResponse:
        return render(
            self.request,
            self.template_name,
            {
                "assignment": self.assignment,
                "evaluation": self.evaluation,
                "criteria_max": CRITERIA_MAX,
            },
        )

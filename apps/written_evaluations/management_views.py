"""Admin-facing assignment/monitoring UI (TZ FR-ASG-002..004, FR-WEV-004..006,
PLAN task 62).

New file — apps/written_evaluations/{models,services,views,urls,forms,
selectors,file_urls,file_views,tasks}.py are owned by other agents and are
left untouched. Every view enforces server-side permission checks via
RoleRequiredMixin (TZ §18.2 — hiding a button is not protection). All
assignment/evaluation mutations go through apps.written_evaluations.services
— this module never mutates a WrittenAssignment/WrittenEvaluation's fields
directly.
"""

from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, Q, QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import DetailView, ListView

from apps.accounts.models import Roles
from apps.common.permissions import RoleRequiredMixin
from apps.competitions.models import Season
from apps.competitions.selectors import get_current_season
from apps.judges.models import JudgeProfile
from apps.memorandums.models import Memorandum, MemorandumStatus
from apps.written_evaluations import services
from apps.written_evaluations.management_forms import ReassignForm, ReopenForm
from apps.written_evaluations.models import AssignmentStatus, WrittenAssignment, WrittenEvaluation

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)
PAGE_SIZE = 20


class ManagementRoleMixin(RoleRequiredMixin):
    allowed_roles = MANAGEMENT_ROLES


def _error_text(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        return " ".join(exc.messages)
    return str(exc)


def _resolve_season(request: HttpRequest) -> Season | None:
    """Explicit `?season=`/POSTed `season` wins; otherwise the current season."""
    season_id = (request.POST.get("season") or request.GET.get("season") or "").strip()
    if season_id:
        return Season.objects.filter(pk=season_id).first()
    return get_current_season()


def _summary_counts(season: Season) -> dict[str, int]:
    now = timezone.now()
    needing_judges_count = (
        Memorandum.objects.filter(season=season, status=MemorandumStatus.SUBMITTED)
        .exclude(active_version=None)
        .annotate(
            active_assignments=Count(
                "assignments", filter=Q(assignments__status=AssignmentStatus.ASSIGNED)
            )
        )
        .filter(active_assignments__lt=services.JUDGES_PER_MEMORANDUM)
        .count()
    )
    active_qs = WrittenAssignment.objects.filter(
        memorandum__season=season, status=AssignmentStatus.ASSIGNED
    )
    return {
        "needing_judges_count": needing_judges_count,
        "active_assignments_count": active_qs.count(),
        "submitted_count": WrittenEvaluation.objects.filter(
            assignment__memorandum__season=season, submitted_at__isnull=False
        ).count(),
        "pending_count": active_qs.filter(evaluation__submitted_at__isnull=True).count(),
        "overdue_count": active_qs.filter(
            deadline__lt=now, evaluation__submitted_at__isnull=True
        ).count(),
    }


# -- Dashboard / list --------------------------------------------------------------


class AssignmentListView(ManagementRoleMixin, ListView):
    """FR-ASG-002..004: per-season summary + assignments table (PLAN task 62)."""

    model = WrittenAssignment
    template_name = "management/written_evaluations/list.html"
    context_object_name = "assignments"
    paginate_by = PAGE_SIZE

    def get_queryset(self) -> QuerySet:
        season = _resolve_season(self.request)
        if season is None:
            return WrittenAssignment.objects.none()
        queryset = (
            WrittenAssignment.objects.filter(memorandum__season=season)
            .select_related("memorandum__team", "judge__user", "evaluation")
            .order_by("-created_at")
        )
        status = self.request.GET.get("status", "").strip()
        if status:
            queryset = queryset.filter(status=status)
        judge_id = self.request.GET.get("judge", "").strip()
        if judge_id:
            queryset = queryset.filter(judge_id=judge_id)
        return queryset

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season = _resolve_season(self.request)
        context["seasons"] = Season.objects.order_by("-year")
        context["selected_season"] = str(season.pk) if season else ""
        context["status_choices"] = AssignmentStatus.choices
        context["selected_status"] = self.request.GET.get("status", "")
        context["selected_judge"] = self.request.GET.get("judge", "")
        context["judges"] = (
            JudgeProfile.objects.filter(written_assignments__memorandum__season=season)
            .select_related("user")
            .distinct()
            .order_by("user__email")
            if season is not None
            else JudgeProfile.objects.none()
        )
        counts = (
            _summary_counts(season)
            if season is not None
            else {
                "needing_judges_count": 0,
                "active_assignments_count": 0,
                "submitted_count": 0,
                "pending_count": 0,
                "overdue_count": 0,
            }
        )
        context.update(counts)
        return context


class AssignJudgesView(ManagementRoleMixin, View):
    """FR-ASG-002: automatic assignment; reports assigned/skipped as messages."""

    def post(self, request: HttpRequest) -> HttpResponseRedirect:
        season = _resolve_season(request)
        if season is None:
            messages.error(request, _("Select a season first."))
            return redirect("wev_mgmt:list")
        try:
            report = services.assign_judges(season, actor=request.user, request=request)
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(
                request,
                _("Assigned %(count)s judge assignment(s).") % {"count": report["assigned"]},
            )
            for line in report["skipped"]:
                messages.warning(request, _("Skipped — %(line)s") % {"line": line})
        return redirect(f"{reverse('wev_mgmt:list')}?season={season.pk}")


# -- Assignment detail --------------------------------------------------------------


class AssignmentDetailView(ManagementRoleMixin, DetailView):
    model = WrittenAssignment
    template_name = "management/written_evaluations/assignment.html"
    context_object_name = "assignment"

    def get_queryset(self) -> QuerySet:
        return WrittenAssignment.objects.select_related(
            "memorandum__team",
            "judge__user",
            "assigned_by",
            "reassigned_from__judge__user",
            "evaluation",
        )

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        assignment: WrittenAssignment = self.object
        context["reassign_form"] = ReassignForm()
        context["reopen_form"] = ReopenForm()
        context["history"] = assignment.memorandum.assignments.select_related(
            "judge__user"
        ).order_by("created_at")
        return context


class ReassignView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        assignment = get_object_or_404(
            WrittenAssignment.objects.select_related("memorandum"), pk=pk
        )
        form = ReassignForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("Select a judge and provide a reason."))
            return redirect("wev_mgmt:assignment", pk=pk)
        try:
            new_assignment = services.reassign(
                assignment,
                form.cleaned_data["judge"],
                actor=request.user,
                reason=form.cleaned_data["reason"],
                request=request,
            )
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
            return redirect("wev_mgmt:assignment", pk=pk)
        messages.success(request, _("Assignment reassigned."))
        return redirect("wev_mgmt:assignment", pk=new_assignment.pk)


class ReopenEvaluationView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        evaluation = get_object_or_404(
            WrittenEvaluation.objects.select_related("assignment__judge__user"), pk=pk
        )
        form = ReopenForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("A reason is required to reopen an evaluation."))
            return redirect("wev_mgmt:assignment", pk=evaluation.assignment_id)
        try:
            services.reopen_evaluation(
                evaluation, actor=request.user, reason=form.cleaned_data["reason"], request=request
            )
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Evaluation reopened."))
        return redirect("wev_mgmt:assignment", pk=evaluation.assignment_id)


# -- Scores overview (FR-WEV-005,006) -----------------------------------------------


class ScoresOverviewView(ManagementRoleMixin, View):
    """The admin pre-results view: per-memorandum judge totals, average, penalty,
    final score and completeness, via `services.memorandum_written_score`."""

    template_name = "management/written_evaluations/scores.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        season = _resolve_season(request)
        rows: list[dict[str, Any]] = []
        if season is not None:
            memoranda = (
                Memorandum.objects.filter(season=season, status=MemorandumStatus.SUBMITTED)
                .select_related("team")
                .order_by("team__anonymous_code", "side")
            )
            for memorandum in memoranda:
                evaluations = list(
                    WrittenEvaluation.objects.filter(
                        assignment__memorandum=memorandum, submitted_at__isnull=False
                    )
                    .select_related("assignment__judge__user")
                    .order_by("created_at")
                )
                rows.append(
                    {
                        "memorandum": memorandum,
                        "evaluations": evaluations,
                        "score": services.memorandum_written_score(memorandum),
                    }
                )
        return render(
            request,
            self.template_name,
            {
                "rows": rows,
                "seasons": Season.objects.order_by("-year"),
                "selected_season": str(season.pk) if season else "",
            },
        )

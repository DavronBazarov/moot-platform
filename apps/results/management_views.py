"""Admin-facing results dashboard + awards UI (TZ FR-RES-001..007).

New file — apps/results/{models,services,views,urls,selectors}.py (public +
team-facing results) are owned by another agent and are left untouched.
Every view enforces server-side permission checks via RoleRequiredMixin
(TZ §18.2 — hiding a button is not protection). Calculation and workflow
transitions go through apps.results.services (`calculate_season_results`,
`set_results_status`) — this module never mutates `TeamSeasonResult` fields
directly. Publishing is the one step that makes results public and notifies
every team (`set_results_status` -> notify_user), so the "advance" POST
requires an explicit confirmation checkbox when the target is PUBLISHED —
checked server-side, per TZ §18.2 (a hidden/disabled button is not
protection). `Award` has no service (plain CRUD, mirroring
`apps.oral_rounds.management_views` Stage/Venue handling).
"""

from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Avg, QuerySet
from django.http import HttpRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import ListView

from apps.accounts.models import Roles
from apps.common.permissions import RoleRequiredMixin
from apps.competitions.models import Season
from apps.competitions.selectors import get_current_season
from apps.oral_rounds.models import SpeakerEvaluation
from apps.results import services
from apps.results.management_forms import AwardForm
from apps.results.models import Award, ResultStatus, TeamSeasonResult

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)
WORKFLOW_ORDER = [
    ResultStatus.CALCULATED,
    ResultStatus.UNDER_REVIEW,
    ResultStatus.APPROVED,
    ResultStatus.PUBLISHED,
]
HINT_LIMIT = 10


class ManagementRoleMixin(RoleRequiredMixin):
    allowed_roles = MANAGEMENT_ROLES


def _error_text(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        return " ".join(exc.messages)
    return str(exc)


def _form_error_text(form) -> str:
    parts = []
    for field, errors in form.errors.items():
        label = _("General") if field == "__all__" else field
        parts.append(f"{label}: {' '.join(errors)}")
    return " ".join(parts) or _("Invalid input.")


def _resolve_season(request: HttpRequest) -> Season | None:
    """Explicit `?season=`/POSTed `season` wins; otherwise the current season."""
    season_id = (request.POST.get("season") or request.GET.get("season") or "").strip()
    if season_id:
        return Season.objects.filter(pk=season_id).first()
    return get_current_season()


def _dashboard_url(season: Season | None) -> str:
    url = reverse("results_mgmt:dashboard")
    return f"{url}?season={season.pk}" if season else url


class ResultsDashboardView(ManagementRoleMixin, ListView):
    model = TeamSeasonResult
    template_name = "management/results/dashboard.html"
    context_object_name = "results"

    def get_queryset(self) -> QuerySet:
        season = _resolve_season(self.request)
        if season is None:
            return TeamSeasonResult.objects.none()
        return (
            TeamSeasonResult.objects.filter(season=season)
            .select_related("team")
            .order_by("rank", "-final_score")
        )

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season = _resolve_season(self.request)
        context["seasons"] = Season.objects.order_by("-year")
        context["selected_season"] = str(season.pk) if season else ""

        if season is None:
            context["current_status"] = None
            context["next_status"] = None
            context["awards"] = Award.objects.none()
            context["editing_award"] = None
            context["award_form"] = AwardForm()
            context["memorandum_hint"] = TeamSeasonResult.objects.none()
            context["speaker_hint"] = []
            return context

        status_labels = dict(ResultStatus.choices)
        statuses = set(context["results"].values_list("status", flat=True))
        current_status = next(iter(statuses)) if len(statuses) == 1 else None
        context["current_status"] = current_status
        context["current_status_label"] = status_labels.get(current_status, "")
        context["mixed_status"] = len(statuses) > 1
        next_status = None
        if current_status in WORKFLOW_ORDER:
            index = WORKFLOW_ORDER.index(current_status)
            if index + 1 < len(WORKFLOW_ORDER):
                next_status = WORKFLOW_ORDER[index + 1]
        context["next_status"] = next_status
        context["next_status_label"] = status_labels.get(next_status, "")

        editing = None
        edit_pk = self.request.GET.get("edit", "").strip()
        if edit_pk:
            editing = Award.objects.filter(pk=edit_pk, season=season).first()
        context["editing_award"] = editing
        context["award_form"] = AwardForm(instance=editing, season=season)
        context["awards"] = Award.objects.filter(season=season).select_related(
            "team", "team_member"
        )

        # -- Auto-suggest hints (FR-RES-007): read-only, selection stays manual --
        context["memorandum_hint"] = (
            TeamSeasonResult.objects.filter(season=season, written_raw__isnull=False)
            .select_related("team")
            .order_by("-written_raw")[:HINT_LIMIT]
        )
        context["speaker_hint"] = (
            SpeakerEvaluation.objects.filter(
                eligible_for_best_speaker=True,
                oral_evaluation__oral_round__stage__season=season,
            )
            .values(
                "team_member_id",
                "team_member__first_name",
                "team_member__last_name",
                "team_member__team__anonymous_code",
            )
            .annotate(avg_score=Avg("score"))
            .order_by("-avg_score")[:HINT_LIMIT]
        )
        return context


# -- Calculation + workflow (FR-RES-001..006) ---------------------------------------


class CalculateResultsView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest) -> HttpResponseRedirect:
        season = _resolve_season(request)
        if season is None:
            messages.error(request, _("Select a season first."))
            return redirect(_dashboard_url(None))
        try:
            ranked = services.calculate_season_results(season, actor=request.user, request=request)
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            incomplete = sum(1 for result in ranked if result.final_score is None)
            report = _("Calculated results for %(count)s team(s).") % {"count": len(ranked)}
            if incomplete:
                report += _(" %(count)s team(s) have incomplete scores (final score pending).") % {
                    "count": incomplete
                }
            messages.success(request, report)
        return redirect(_dashboard_url(season))


class ResultsStatusAdvanceView(ManagementRoleMixin, View):
    """Moves ALL of a season's results to the next workflow stage only."""

    def post(self, request: HttpRequest) -> HttpResponseRedirect:
        season = _resolve_season(request)
        if season is None:
            messages.error(request, _("Select a season first."))
            return redirect(_dashboard_url(None))
        target_status = request.POST.get("target_status", "").strip()
        if target_status == ResultStatus.PUBLISHED and request.POST.get("confirm_publish") != "on":
            messages.error(
                request,
                _(
                    "Confirm that publishing becomes public and teams are notified "
                    "before continuing."
                ),
            )
            return redirect(_dashboard_url(season))
        try:
            count = services.set_results_status(
                season, target_status, actor=request.user, request=request
            )
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(
                request,
                _("%(count)s result(s) moved to %(status)s.")
                % {"count": count, "status": target_status},
            )
        return redirect(_dashboard_url(season))


# -- Awards (FR-RES-007, no service — plain CRUD) ------------------------------------


class AwardCreateView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest) -> HttpResponseRedirect:
        season = _resolve_season(request)
        if season is None:
            messages.error(request, _("Select a season first."))
            return redirect(_dashboard_url(None))
        form = AwardForm(request.POST, season=season)
        if not form.is_valid():
            messages.error(request, _form_error_text(form))
            return redirect(_dashboard_url(season))
        award = form.save(commit=False)
        award.season = season
        award.approved_by = request.user
        award.save()
        messages.success(request, _('Award "%(title)s" created.') % {"title": award.title})
        return redirect(_dashboard_url(season))


class AwardUpdateView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        award = get_object_or_404(Award, pk=pk)
        form = AwardForm(request.POST, instance=award, season=award.season)
        if not form.is_valid():
            messages.error(request, _form_error_text(form))
            return redirect(f"{_dashboard_url(award.season)}&edit={pk}")
        form.save()
        messages.success(request, _('Award "%(title)s" updated.') % {"title": award.title})
        return redirect(_dashboard_url(award.season))


class AwardDeleteView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        award = get_object_or_404(Award, pk=pk)
        season, title = award.season, award.title
        award.delete()
        messages.success(request, _('Award "%(title)s" deleted.') % {"title": title})
        return redirect(_dashboard_url(season))

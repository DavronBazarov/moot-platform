"""Admin-facing team application review workflow (TZ FR-TEAM-007..010, §12.3).

New file — apps/teams/{models,services,forms,views,urls,file_urls,file_views}.py
are owned by another agent and are left untouched. Every view enforces
server-side permission checks via RoleRequiredMixin (TZ §18.2 — hiding a
button is not protection). All status transitions go through
apps.teams.services — this module never mutates `Team.status` directly.
"""

from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, Q, QuerySet
from django.http import HttpRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import DetailView

from apps.accounts.models import Roles
from apps.audit.services import log_action
from apps.common.permissions import RoleRequiredMixin
from apps.competitions.models import Season
from apps.content.management_views import SearchableListView
from apps.teams import services
from apps.teams.management_forms import (
    ChangeRequestDecisionForm,
    DisqualifyTeamForm,
    OverrideCodeForm,
    RejectTeamForm,
    ReturnForCorrectionForm,
    WithdrawTeamForm,
)
from apps.teams.models import Team, TeamChangeRequest, TeamStatus
from apps.teams.services import InvalidTransition

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)
ACTIONABLE_STATUSES = {TeamStatus.SUBMITTED, TeamStatus.UNDER_REVIEW, TeamStatus.APPROVED}


class ManagementRoleMixin(RoleRequiredMixin):
    allowed_roles = MANAGEMENT_ROLES


def _error_text(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        return " ".join(exc.messages)
    return str(exc)


def _redirect_to_detail(pk) -> HttpResponseRedirect:
    return redirect("teams_mgmt:detail", pk=pk)


# -- List / detail ---------------------------------------------------------------


class TeamListView(SearchableListView):
    """Search by code / name / institution / representative email; filter by status & season."""

    model = Team
    template_name = "management/teams/list.html"
    context_object_name = "teams"
    # Shifr jadvalda alohida ustun va memorandum fayl nomida ham shu turadi —
    # administrator aynan shu bo'yicha qidiradi.
    search_fields = (
        "anonymous_code",
        "name",
        "institution__name",
        "representative_user__email",
        "contact_email",
    )

    def get_queryset(self) -> QuerySet:
        queryset = (
            super()
            .get_queryset()
            .select_related("season", "institution", "representative_user")
            .annotate(
                members_count=Count("members", filter=Q(members__is_active=True), distinct=True)
            )
            .order_by("-created_at")
        )
        status = self.request.GET.get("status", "").strip()
        if status:
            queryset = queryset.filter(status=status)
        season_id = self.request.GET.get("season", "").strip()
        if season_id:
            queryset = queryset.filter(season_id=season_id)
        return queryset

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["status_choices"] = TeamStatus.choices
        context["seasons"] = Season.objects.order_by("-year")
        context["selected_status"] = self.request.GET.get("status", "")
        context["selected_season"] = self.request.GET.get("season", "")
        return context


class TeamDetailView(ManagementRoleMixin, DetailView):
    model = Team
    template_name = "management/teams/detail.html"
    context_object_name = "team"

    def get_queryset(self) -> QuerySet:
        return Team.objects.select_related(
            "season", "institution", "representative_user", "approved_by"
        ).prefetch_related("members", "change_requests__requested_by")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        team: Team = self.object
        context["members"] = team.members.all()
        context["coach"] = getattr(team, "coach", None)
        context["change_requests"] = team.change_requests.all()
        context["actionable"] = team.status in ACTIONABLE_STATUSES
        context["return_for_correction_form"] = ReturnForCorrectionForm()
        context["reject_form"] = RejectTeamForm()
        context["disqualify_form"] = DisqualifyTeamForm()
        context["withdraw_form"] = WithdrawTeamForm()
        context["override_code_form"] = OverrideCodeForm(initial={"new_code": team.anonymous_code})
        context["change_request_decision_form"] = ChangeRequestDecisionForm()
        return context


# -- Status transition actions (POST-only; each wraps a single services call) -----


class StartReviewView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        team = get_object_or_404(Team, pk=pk)
        try:
            services.start_review(team, actor=request.user, request=request)
        except (InvalidTransition, ValidationError) as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Team moved to Under Review."))
        return _redirect_to_detail(pk)


class ApproveTeamView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        team = get_object_or_404(Team, pk=pk)
        try:
            services.approve_team(team, actor=request.user, request=request)
        except (InvalidTransition, ValidationError) as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Team approved; anonymous code assigned."))
        return _redirect_to_detail(pk)


class ReturnForCorrectionView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        team = get_object_or_404(Team, pk=pk)
        form = ReturnForCorrectionForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("A comment is required to request corrections."))
            return _redirect_to_detail(pk)
        try:
            services.return_for_correction(
                team, actor=request.user, comment=form.cleaned_data["comment"], request=request
            )
        except (InvalidTransition, ValidationError) as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Team returned for correction."))
        return _redirect_to_detail(pk)


class RejectTeamView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        team = get_object_or_404(Team, pk=pk)
        form = RejectTeamForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("A rejection reason is required."))
            return _redirect_to_detail(pk)
        try:
            services.reject_team(
                team, actor=request.user, reason=form.cleaned_data["reason"], request=request
            )
        except (InvalidTransition, ValidationError) as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Team rejected."))
        return _redirect_to_detail(pk)


class DisqualifyTeamView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        team = get_object_or_404(Team, pk=pk)
        form = DisqualifyTeamForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("A disqualification reason is required."))
            return _redirect_to_detail(pk)
        try:
            services.disqualify_team(
                team, actor=request.user, reason=form.cleaned_data["reason"], request=request
            )
        except (InvalidTransition, ValidationError) as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Team disqualified."))
        return _redirect_to_detail(pk)


class WithdrawTeamView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        team = get_object_or_404(Team, pk=pk)
        form = WithdrawTeamForm(request.POST)
        reason = form.cleaned_data.get("reason", "") if form.is_valid() else ""
        try:
            services.withdraw_team(team, actor=request.user, reason=reason, request=request)
        except (InvalidTransition, ValidationError) as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Team withdrawn."))
        return _redirect_to_detail(pk)


class OverrideCodeView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        team = get_object_or_404(Team, pk=pk)
        form = OverrideCodeForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("A new code is required."))
            return _redirect_to_detail(pk)
        try:
            services.override_anonymous_code(
                team,
                new_code=form.cleaned_data["new_code"],
                actor=request.user,
                reason=form.cleaned_data["reason"],
                request=request,
            )
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Anonymous code updated."))
        return _redirect_to_detail(pk)


class ChangeRequestDecideView(ManagementRoleMixin, View):
    """No service exists for this decision yet — direct model update + audit log."""

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        change_request = get_object_or_404(TeamChangeRequest.objects.select_related("team"), pk=pk)
        form = ChangeRequestDecisionForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("Select a decision (approve or reject)."))
            return _redirect_to_detail(change_request.team_id)

        before_status = change_request.status
        change_request.status = form.cleaned_data["status"]
        change_request.admin_comment = form.cleaned_data["admin_comment"]
        change_request.decided_by = request.user
        change_request.decided_at = timezone.now()
        change_request.save(
            update_fields=["status", "admin_comment", "decided_by", "decided_at", "updated_at"]
        )
        log_action(
            actor=request.user,
            action="team.change_request_decided",
            obj=change_request,
            before={"status": before_status},
            after={"status": change_request.status},
            reason=change_request.admin_comment,
            request=request,
        )
        messages.success(request, _("Change request decision recorded."))
        return _redirect_to_detail(change_request.team_id)

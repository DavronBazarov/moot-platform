"""Admin-facing judge application review workflow (TZ FR-JUD-002..004, §12.5).

New file — apps/judges/{models,services,views,urls,file_urls,file_views}.py are
owned by another agent and are left untouched. Every view enforces server-side
permission checks via RoleRequiredMixin (TZ §18.2 — hiding a button is not
protection). All status transitions go through apps.judges.services; this
module never mutates `JudgeProfile.status` directly. Document verification has
no dedicated service yet, so it is a direct model update + `log_action` call,
mirroring `apps.teams.management_views.ChangeRequestDecideView`.
"""

from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, QuerySet
from django.http import HttpRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import DetailView, ListView

from apps.accounts.models import Roles
from apps.audit.services import log_action
from apps.common.permissions import RoleRequiredMixin
from apps.competitions.selectors import get_current_season
from apps.content.management_views import SearchableListView
from apps.judges import services
from apps.judges.management_forms import (
    ReinstateJudgeForm,
    RejectJudgeForm,
    SuspendJudgeForm,
    WorkloadForm,
)
from apps.judges.models import ConflictDeclaration, JudgeDocument, JudgeProfile, JudgeStatus
from apps.judges.services import InvalidTransition

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)
ACTIONABLE_STATUSES = {
    JudgeStatus.SUBMITTED,
    JudgeStatus.UNDER_REVIEW,
    JudgeStatus.APPROVED,
    JudgeStatus.SUSPENDED,
}
PAGE_SIZE = 20


class ManagementRoleMixin(RoleRequiredMixin):
    allowed_roles = MANAGEMENT_ROLES


def _error_text(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        return " ".join(exc.messages)
    return str(exc)


def _redirect_to_detail(pk) -> HttpResponseRedirect:
    return redirect("judges_mgmt:detail", pk=pk)


# -- List / detail ---------------------------------------------------------------


class JudgeListView(SearchableListView):
    """Search by name / email / organization / country; filter by status."""

    model = JudgeProfile
    template_name = "management/judges/list.html"
    context_object_name = "judges"
    # Ism birinchi ustunda turadi, shuning uchun qidiruvda ham bo'lishi shart —
    # `apps/accounts/management_views.py` dagi foydalanuvchilar ro'yxati kabi.
    search_fields = (
        "user__first_name",
        "user__last_name",
        "user__email",
        "organization",
        "country",
    )

    def get_queryset(self) -> QuerySet:
        queryset = (
            super()
            .get_queryset()
            .select_related("user")
            .prefetch_related("expertises")
            .annotate(documents_count=Count("documents", distinct=True))
            .order_by("-created_at")
        )
        status = self.request.GET.get("status", "").strip()
        if status:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["status_choices"] = JudgeStatus.choices
        context["selected_status"] = self.request.GET.get("status", "")
        return context


class JudgeDetailView(ManagementRoleMixin, DetailView):
    model = JudgeProfile
    template_name = "management/judges/detail.html"
    context_object_name = "judge"

    def get_queryset(self) -> QuerySet:
        return JudgeProfile.objects.select_related("user", "approved_by").prefetch_related(
            "expertises", "documents", "availability", "conflicts__team", "conflicts__institution"
        )

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        judge: JudgeProfile = self.object
        context["expertises"] = judge.expertises.all()
        context["documents"] = judge.documents.all()
        context["availability"] = judge.availability.all()
        context["conflicts"] = judge.conflicts.all()
        context["actionable"] = judge.status in ACTIONABLE_STATUSES
        context["reject_form"] = RejectJudgeForm()
        context["suspend_form"] = SuspendJudgeForm()
        context["reinstate_form"] = ReinstateJudgeForm()
        context["workload_form"] = WorkloadForm(
            initial={
                "max_written_assignments": judge.max_written_assignments,
                "max_oral_rounds": judge.max_oral_rounds,
            }
        )
        return context


# -- Status transition actions (POST-only; each wraps a single services call) -----


class StartReviewView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        profile = get_object_or_404(JudgeProfile, pk=pk)
        try:
            services.start_review(profile, actor=request.user, request=request)
        except (InvalidTransition, ValidationError) as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Judge application moved to Under Review."))
        return _redirect_to_detail(pk)


class ApproveJudgeView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        profile = get_object_or_404(JudgeProfile, pk=pk)
        try:
            services.approve_judge(profile, actor=request.user, request=request)
        except (InvalidTransition, ValidationError) as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Judge approved."))
        return _redirect_to_detail(pk)


class RejectJudgeView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        profile = get_object_or_404(JudgeProfile, pk=pk)
        form = RejectJudgeForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("A rejection reason is required."))
            return _redirect_to_detail(pk)
        try:
            services.reject_judge(
                profile, actor=request.user, reason=form.cleaned_data["reason"], request=request
            )
        except (InvalidTransition, ValidationError) as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Judge application rejected."))
        return _redirect_to_detail(pk)


class SuspendJudgeView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        profile = get_object_or_404(JudgeProfile, pk=pk)
        form = SuspendJudgeForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("A suspension reason is required."))
            return _redirect_to_detail(pk)
        try:
            services.suspend_judge(
                profile, actor=request.user, reason=form.cleaned_data["reason"], request=request
            )
        except (InvalidTransition, ValidationError) as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Judge suspended."))
        return _redirect_to_detail(pk)


class ReinstateJudgeView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        profile = get_object_or_404(JudgeProfile, pk=pk)
        form = ReinstateJudgeForm(request.POST)
        reason = form.cleaned_data.get("reason", "") if form.is_valid() else ""
        try:
            services.reinstate_judge(profile, actor=request.user, reason=reason, request=request)
        except (InvalidTransition, ValidationError) as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Judge reinstated."))
        return _redirect_to_detail(pk)


class SetWorkloadView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        profile = get_object_or_404(JudgeProfile, pk=pk)
        form = WorkloadForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("Enter valid workload limits (0-50)."))
            return _redirect_to_detail(pk)
        services.set_workload(
            profile,
            actor=request.user,
            max_written=form.cleaned_data["max_written_assignments"],
            max_oral=form.cleaned_data["max_oral_rounds"],
            request=request,
        )
        messages.success(request, _("Workload limits updated."))
        return _redirect_to_detail(pk)


# -- Document verification (no service yet — direct model update + audit log) -----


class DocumentDecideView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        document = get_object_or_404(JudgeDocument.objects.select_related("judge"), pk=pk)
        decision = request.POST.get("decision", "")
        valid_decisions = {
            JudgeDocument.VerificationStatus.VERIFIED,
            JudgeDocument.VerificationStatus.REJECTED,
        }
        if decision not in valid_decisions:
            messages.error(request, _("Select verify or reject."))
            return _redirect_to_detail(document.judge_id)

        before_status = document.verification_status
        document.verification_status = decision
        document.save(update_fields=["verification_status", "updated_at"])
        log_action(
            actor=request.user,
            action="judge.document_verified",
            obj=document,
            before={"verification_status": before_status},
            after={"verification_status": decision},
            request=request,
        )
        messages.success(request, _("Document verification status updated."))
        return _redirect_to_detail(document.judge_id)


# -- Conflicts overview ------------------------------------------------------------


class ConflictsOverviewView(ManagementRoleMixin, ListView):
    """FR-JUD-004: all declarations of the current season (admins may see team names —
    TZ §7 restricts the shifr–jamoa link to admins only, not that admins can't see it)."""

    model = ConflictDeclaration
    template_name = "management/judges/conflicts.html"
    context_object_name = "declarations"
    paginate_by = PAGE_SIZE

    def get_queryset(self) -> QuerySet:
        season = get_current_season()
        if season is None:
            return ConflictDeclaration.objects.none()
        queryset = (
            ConflictDeclaration.objects.filter(season=season)
            .select_related("judge__user", "team", "institution")
            .order_by("-created_at")
        )
        if self.request.GET.get("has_conflict") == "1":
            queryset = queryset.filter(has_conflict=True)
        return queryset

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["season"] = get_current_season()
        context["selected_has_conflict"] = self.request.GET.get("has_conflict", "")
        return context

"""Admin-facing memorandum monitoring UI (TZ FR-MEM-005..009, BR-PEN-002, §23).

New file — apps/memorandums/{models,services,forms,views,urls,file_urls,
file_views,tasks}.py are owned by another agent and are left untouched. Every
view enforces server-side permission checks via RoleRequiredMixin (TZ §18.2 —
hiding a button is not protection). All status/penalty/anonymity mutations go
through apps.memorandums.services — this module never mutates a Memorandum's
fields directly.
"""

from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import DetailView

from apps.accounts.models import Roles
from apps.common.permissions import RoleRequiredMixin
from apps.competitions.models import Season
from apps.content.management_views import SearchableListView
from apps.memorandums import services
from apps.memorandums.management_forms import (
    AnonymityStatusForm,
    DeadlineExtensionForm,
    LateExceptionForm,
    PenaltyOverrideForm,
)
from apps.memorandums.models import (
    AnonymityStatus,
    Memorandum,
    MemorandumStatus,
    ScanStatus,
    Side,
)

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)


class ManagementRoleMixin(RoleRequiredMixin):
    allowed_roles = MANAGEMENT_ROLES


def _error_text(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        return " ".join(exc.messages)
    return str(exc)


def _redirect_to_detail(pk) -> HttpResponseRedirect:
    return redirect("memorandums_mgmt:detail", pk=pk)


# -- List / detail ---------------------------------------------------------------


class MemorandumListView(SearchableListView):
    """Filter by season/side/status/anonymity/scan; search by code or team name."""

    model = Memorandum
    template_name = "management/memorandums/list.html"
    context_object_name = "memoranda"
    search_fields = ("team__anonymous_code", "team__name")

    def get_queryset(self) -> QuerySet:
        queryset = (
            super()
            .get_queryset()
            .select_related("team", "team__institution", "season", "active_version")
            .annotate(versions_count=Count("versions", distinct=True))
            .order_by("team__anonymous_code", "side")
        )
        season_id = self.request.GET.get("season", "").strip()
        if season_id:
            queryset = queryset.filter(season_id=season_id)
        side = self.request.GET.get("side", "").strip()
        if side:
            queryset = queryset.filter(side=side)
        status = self.request.GET.get("status", "").strip()
        if status:
            queryset = queryset.filter(status=status)
        if self.request.GET.get("anonymity", "").strip() == "flagged":
            queryset = queryset.filter(anonymity_status=AnonymityStatus.FLAGGED)
        scan = self.request.GET.get("scan", "").strip()
        if scan:
            queryset = queryset.filter(active_version__malware_scan_status=scan)
        return queryset

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season_id = self.request.GET.get("season", "").strip()
        # Summary counters reflect only the season filter, not the other
        # column filters, so admins see the full picture for that season.
        counts_qs = Memorandum.objects.all()
        if season_id:
            counts_qs = counts_qs.filter(season_id=season_id)
        context["seasons"] = Season.objects.order_by("-year")
        context["side_choices"] = Side.choices
        context["status_choices"] = MemorandumStatus.choices
        context["scan_choices"] = ScanStatus.choices
        context["selected_season"] = season_id
        context["selected_side"] = self.request.GET.get("side", "")
        context["selected_status"] = self.request.GET.get("status", "")
        context["selected_anonymity"] = self.request.GET.get("anonymity", "")
        context["selected_scan"] = self.request.GET.get("scan", "")
        context["submitted_count"] = counts_qs.filter(status=MemorandumStatus.SUBMITTED).count()
        context["not_submitted_count"] = counts_qs.filter(
            status=MemorandumStatus.NOT_SUBMITTED
        ).count()
        context["disqualified_count"] = counts_qs.filter(
            status=MemorandumStatus.DISQUALIFIED
        ).count()
        context["flagged_count"] = counts_qs.filter(
            anonymity_status=AnonymityStatus.FLAGGED
        ).count()
        return context


class MemorandumDetailView(ManagementRoleMixin, DetailView):
    model = Memorandum
    template_name = "management/memorandums/detail.html"
    context_object_name = "memorandum"

    def get_queryset(self) -> QuerySet:
        return Memorandum.objects.select_related(
            "team", "team__institution", "season", "active_version"
        ).prefetch_related("versions")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        memorandum: Memorandum = self.object
        context["versions"] = memorandum.versions.all()
        context["ai_declaration"] = getattr(memorandum, "ai_declaration", None)
        context["deadline"] = services.get_deadline(memorandum)
        context["penalty_form"] = PenaltyOverrideForm(initial={"points": memorandum.penalty_points})
        context["exception_form"] = LateExceptionForm(
            initial={"reason": memorandum.late_exception_reason}
        )
        context["anonymity_form"] = AnonymityStatusForm(
            initial={"status": memorandum.anonymity_status}
        )
        return context


# -- Actions (POST-only; each wraps a single services call) -----------------------


class PenaltyOverrideView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        memorandum = get_object_or_404(Memorandum, pk=pk)
        form = PenaltyOverrideForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("Enter valid penalty points and a reason."))
            return _redirect_to_detail(pk)
        try:
            services.override_penalty(
                memorandum,
                points=form.cleaned_data["points"],
                actor=request.user,
                reason=form.cleaned_data["reason"],
                request=request,
            )
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Penalty overridden."))
        return _redirect_to_detail(pk)


class LateExceptionView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        memorandum = get_object_or_404(Memorandum, pk=pk)
        form = LateExceptionForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("A reason is required for a late-submission exception."))
            return _redirect_to_detail(pk)
        try:
            services.grant_late_exception(
                memorandum,
                actor=request.user,
                reason=form.cleaned_data["reason"],
                request=request,
            )
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Late-submission exception granted."))
        return _redirect_to_detail(pk)


class AnonymityStatusView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        memorandum = get_object_or_404(Memorandum, pk=pk)
        form = AnonymityStatusForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("Select a valid anonymity status."))
            return _redirect_to_detail(pk)
        try:
            services.set_anonymity_status(
                memorandum,
                status=form.cleaned_data["status"],
                actor=request.user,
                reason=form.cleaned_data.get("reason", ""),
                request=request,
            )
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Anonymity status updated."))
        return _redirect_to_detail(pk)


# -- Outage mode (FR-MEM-009) -------------------------------------------------------


class DeadlineExtensionView(ManagementRoleMixin, View):
    """Extend a deadline for ALL approved teams at once (confirmed technical outage)."""

    template_name = "management/memorandums/deadline_extension.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        return render(request, self.template_name, {"form": DeadlineExtensionForm()})

    def post(self, request: HttpRequest) -> HttpResponse:
        form = DeadlineExtensionForm(request.POST)
        if not form.is_valid():
            messages.error(
                request, _("Deadline not extended — check the highlighted fields and try again.")
            )
            return render(request, self.template_name, {"form": form})
        try:
            services.extend_deadline_for_all(
                form.cleaned_data["season"],
                form.cleaned_data["deadline_type"],
                form.cleaned_data["new_ends_at"],
                actor=request.user,
                reason=form.cleaned_data["reason"],
                request=request,
            )
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
            return render(request, self.template_name, {"form": form})
        messages.success(
            request, _("Deadline extended for all approved teams; notifications sent.")
        )
        return redirect("memorandums_mgmt:deadline-extension")

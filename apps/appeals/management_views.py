"""Admin-facing appeal/penalty review UI (TZ FR-APL-003..005).

New file — apps/appeals/{models,services,forms,views,urls}.py (team-facing
appeal submission) are owned by another agent and are left untouched. Every
view enforces server-side permission checks via RoleRequiredMixin (TZ §18.2 —
hiding a button is not protection). All status/penalty mutations go through
apps.appeals.services (`set_appeal_status`, `apply_penalty`,
`deactivate_penalty`) — this module never mutates those fields directly.

Evidence files live on `private_storage` (TZ §18.4: no open `/media/` URL) —
`EvidenceDownloadView` below is the only way to fetch one, and it is
admin/superadmin-only (unlike e.g. `apps.judges.file_views.judge_document`,
which also allows the document's owner; an appeal's evidence has no single
"owner" end-user role that should read every file in it, so this stays
management-only per the brief).
"""

from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.http import FileResponse, Http404, HttpRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import DetailView, ListView

from apps.accounts.models import Roles
from apps.appeals import services
from apps.appeals.management_forms import PenaltyForm
from apps.appeals.models import Appeal, AppealEvidence, AppealStatus, Penalty
from apps.appeals.services import APPEAL_TRANSITIONS
from apps.common.permissions import RoleRequiredMixin
from apps.competitions.models import Season

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)
PAGE_SIZE = 20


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


# -- List / detail ---------------------------------------------------------------


class AppealListView(ManagementRoleMixin, ListView):
    """Filter by `?status=`/`?season=` (FR-APL-003)."""

    model = Appeal
    template_name = "management/appeals/list.html"
    context_object_name = "appeals"
    paginate_by = PAGE_SIZE

    def get_queryset(self) -> QuerySet:
        queryset = Appeal.objects.select_related("team", "team__institution", "season").order_by(
            "-submitted_at"
        )
        season_id = self.request.GET.get("season", "").strip()
        if season_id:
            queryset = queryset.filter(season_id=season_id)
        status = self.request.GET.get("status", "").strip()
        if status:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["seasons"] = Season.objects.order_by("-year")
        context["status_choices"] = AppealStatus.choices
        context["selected_season"] = self.request.GET.get("season", "")
        context["selected_status"] = self.request.GET.get("status", "")
        return context


class AppealDetailView(ManagementRoleMixin, DetailView):
    model = Appeal
    template_name = "management/appeals/detail.html"
    context_object_name = "appeal"

    def get_queryset(self) -> QuerySet:
        return Appeal.objects.select_related(
            "team", "team__institution", "season", "related_team", "related_round", "decided_by"
        )

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        appeal: Appeal = self.object
        context["evidence"] = appeal.evidence.all()
        status_labels = dict(AppealStatus.choices)
        context["allowed_transitions"] = [
            (status, status_labels.get(status, status))
            for status in sorted(APPEAL_TRANSITIONS.get(appeal.status, set()))
        ]
        context["penalty_form"] = PenaltyForm()
        context["penalties"] = appeal.penalties.select_related("applied_by").all()
        return context


# -- Status transition (FR-APL-003,004) --------------------------------------------


class AppealStatusChangeView(ManagementRoleMixin, View):
    """One form, several submit buttons (`new_status`) — mirrors
    `apps.judges.management_views.DocumentDecideView`. The state machine and
    the "decision text required for satisfied/rejected" rule both live in
    `services.set_appeal_status`."""

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        appeal = get_object_or_404(Appeal, pk=pk)
        new_status = request.POST.get("new_status", "").strip()
        decision = request.POST.get("decision", "").strip()
        try:
            services.set_appeal_status(
                appeal, new_status, actor=request.user, decision=decision, request=request
            )
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(
                request,
                _("Appeal moved to %(status)s.") % {"status": appeal.get_status_display()},
            )
        return redirect("appeals_mgmt:detail", pk=pk)


# -- Penalties (FR-APL-004) ----------------------------------------------------------


class AppealPenaltyCreateView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        appeal = get_object_or_404(Appeal, pk=pk)
        form = PenaltyForm(request.POST)
        if not form.is_valid():
            messages.error(request, _form_error_text(form))
            return redirect("appeals_mgmt:detail", pk=pk)
        try:
            services.apply_penalty(
                team=appeal.team,
                points=form.cleaned_data["points"],
                reason=form.cleaned_data["reason"],
                actor=request.user,
                penalty_type=form.cleaned_data["type"],
                appeal=appeal,
                request=request,
            )
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Penalty applied."))
        return redirect("appeals_mgmt:detail", pk=pk)


class PenaltyDeactivateView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        penalty = get_object_or_404(Penalty.objects.select_related("appeal"), pk=pk)
        appeal_pk = penalty.appeal_id
        reason = request.POST.get("reason", "").strip()
        try:
            services.deactivate_penalty(penalty, actor=request.user, reason=reason, request=request)
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Penalty deactivated."))
        if appeal_pk:
            return redirect("appeals_mgmt:detail", pk=appeal_pk)
        return redirect("appeals_mgmt:list")


# -- Evidence download (TZ §18.4, admin-only) ---------------------------------------


class EvidenceDownloadView(ManagementRoleMixin, View):
    """`evidence/<uuid:pk>/download/` — the only way to fetch a private
    evidence file; admin/superadmin only (see module docstring)."""

    def get(self, request: HttpRequest, pk):
        evidence = get_object_or_404(AppealEvidence.objects.select_related("appeal"), pk=pk)
        if not evidence.file:
            raise Http404
        filename = evidence.file.name.rsplit("/", 1)[-1]
        return FileResponse(evidence.file.open("rb"), as_attachment=True, filename=filename)

"""HTTP views for the team-facing appeals UI (TZ FR-APL-001,002,005, §15.2).

Business logic (approved-team check, appeal creation, transitions) lives in
`apps.appeals.services` — views only orchestrate the request/response cycle
and call into it, per the layering rule in CLAUDE.md. `AppealEvidence` rows
are simple child records created directly here from `request.FILES.getlist`
(no dedicated service call — mirrors how `TeamChangeRequest.document` is
handled by `apps.teams.views.ChangeRequestCreateView`, just repeated per file).
"""

from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse, HttpResponseForbidden
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import TemplateView

from apps.appeals import services
from apps.appeals.forms import AppealForm
from apps.appeals.models import AppealEvidence, AppealStatus
from apps.competitions.selectors import get_current_season
from apps.oral_rounds.selectors import team_rounds
from apps.teams.models import Team, TeamStatus
from apps.teams.selectors import get_team_for
from apps.teams.views import RepresentativeRequiredMixin

STATUS_BADGE_CLASSES = {
    AppealStatus.SUBMITTED: "border-blue-300 bg-blue-50 text-blue-800",
    AppealStatus.UNDER_REVIEW: "border-amber-300 bg-amber-50 text-amber-800",
    AppealStatus.INFO_REQUESTED: "border-orange-300 bg-orange-50 text-orange-800",
    AppealStatus.SATISFIED: "border-green-300 bg-green-50 text-green-800",
    AppealStatus.REJECTED: "border-red-300 bg-red-100 text-red-900",
    AppealStatus.CLOSED: "border-slate-300 bg-slate-100 text-slate-600",
}
DEFAULT_BADGE_CLASS = "border-slate-300 bg-slate-50 text-slate-700"
EXCERPT_LENGTH = 160


def _resolve_team(request: HttpRequest) -> Team | None:
    """The caller's own team for the current season — never taken from the URL."""
    season = get_current_season()
    return get_team_for(request.user, season) if season else None


def _excerpt(text: str, length: int = EXCERPT_LENGTH) -> str:
    text = text.strip()
    return text if len(text) <= length else text[:length].rstrip() + "…"


class AppealListView(RepresentativeRequiredMixin, TemplateView):
    """`/team/appeals/` — the caller's own team's appeals (TZ §15.2)."""

    template_name = "appeals/list.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._representative_guard(request)
        if guard is not None:
            return guard
        self.team = _resolve_team(request)
        if self.team is None:
            messages.info(request, _("Create your team application first."))
            return redirect("teams:apply")
        if self.team.status != TeamStatus.APPROVED:
            return HttpResponseForbidden(_("Appeals are only available for approved teams."))
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["team"] = self.team
        context["rows"] = [
            {
                "appeal": appeal,
                "excerpt": _excerpt(appeal.description),
                "status_badge_class": STATUS_BADGE_CLASSES.get(appeal.status, DEFAULT_BADGE_CLASS),
            }
            for appeal in self.team.appeals.all()
        ]
        return context


class AppealCreateView(RepresentativeRequiredMixin, View):
    """`/team/appeals/new/` — submit a new appeal (FR-APL-001,002)."""

    template_name = "appeals/form.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._representative_guard(request)
        if guard is not None:
            return guard
        self.team = _resolve_team(request)
        if self.team is None:
            messages.info(request, _("Create your team application first."))
            return redirect("teams:apply")
        if self.team.status != TeamStatus.APPROVED:
            return HttpResponseForbidden(_("Appeals are only available for approved teams."))
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        return self._render(AppealForm(rounds_queryset=team_rounds(self.team)))

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = AppealForm(request.POST, rounds_queryset=team_rounds(self.team))
        if not form.is_valid():
            return self._render(form)
        try:
            appeal = services.submit_appeal(
                self.team,
                description=form.cleaned_data["description"],
                requested_action=form.cleaned_data["requested_action"],
                related_round=form.cleaned_data.get("related_round"),
                request=request,
            )
        except ValidationError as exc:
            for message in exc.messages:
                form.add_error(None, message)
            return self._render(form)
        for uploaded_file in request.FILES.getlist("evidence"):
            AppealEvidence.objects.create(appeal=appeal, file=uploaded_file)
        messages.success(request, _("Appeal submitted."))
        return redirect("appeals:list")

    def _render(self, form: AppealForm) -> HttpResponse:
        return render(self.request, self.template_name, {"team": self.team, "form": form})

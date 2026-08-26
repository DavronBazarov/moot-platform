"""HTTP views for the team-facing memorandum UI (TZ FR-MEM-001..008, §15.2).

Business logic (upload validation, penalties, the 24-hour rule) lives in
`apps.memorandums.services` — views only orchestrate requests/responses and call
into it. Read-only aggregation lives in `apps.memorandums.selectors`.

SECURITY: every view here derives the team strictly from `request.user` via
`apps.teams.selectors.get_team_for`. The only per-side identifier accepted from
the URL is the `side` literal (`"claimant"`/`"respondent"`), validated against
`Side.values` — never a memorandum/team primary key — so a representative can
never reach another team's memorandum by editing the URL.
"""

from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views import View
from django.views.generic import TemplateView

from apps.common.badges import badge
from apps.competitions.selectors import get_current_season
from apps.memorandums import services
from apps.memorandums.forms import AIDeclarationForm, MemorandumUploadForm
from apps.memorandums.models import (
    AnonymityStatus,
    Memorandum,
    MemorandumStatus,
    ScanStatus,
    Side,
)
from apps.memorandums.selectors import deadline_info, get_memoranda_for
from apps.teams.models import Team, TeamStatus
from apps.teams.selectors import get_team_for
from apps.teams.views import RepresentativeRequiredMixin

DEFAULT_BADGE_CLASS = badge("gray")

MEMORANDUM_STATUS_BADGE_CLASSES = {
    MemorandumStatus.NOT_SUBMITTED: badge("gray"),
    MemorandumStatus.SUBMITTED: badge("green"),
    MemorandumStatus.DISQUALIFIED: badge("red"),
}
ANONYMITY_BADGE_CLASSES = {
    AnonymityStatus.PENDING: badge("amber"),
    AnonymityStatus.PASSED: badge("green"),
    AnonymityStatus.FLAGGED: badge("red"),
}
# FR-MEM-005: representatives never see the word "flagged" verbatim — organizers
# review flagged files, so the copy reflects that instead of sounding punitive.
ANONYMITY_LABELS = {
    AnonymityStatus.FLAGGED: gettext_lazy("Under review by organizers"),
}
SCAN_BADGE_CLASSES = {
    ScanStatus.PENDING: badge("gray"),
    ScanStatus.CLEAN: badge("green"),
    ScanStatus.INFECTED: badge("red"),
    ScanStatus.ERROR: badge("amber"),
}


def _resolve_team(request: HttpRequest) -> Team | None:
    """The caller's own team for the current season — never taken from the URL."""
    season = get_current_season()
    return get_team_for(request.user, season) if season else None


def _not_approved_response(request: HttpRequest, team: Team) -> HttpResponse:
    return render(request, "memorandums/not_approved.html", {"team": team}, status=403)


# -- Overview ---------------------------------------------------------------


class MemorandumOverview(RepresentativeRequiredMixin, TemplateView):
    """`/team/memorandums/` — Claimant/Respondent status cards (TZ §15.2)."""

    template_name = "memorandums/overview.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._representative_guard(request)
        if guard is not None:
            return guard
        self.team = _resolve_team(request)
        if self.team is None:
            messages.info(request, _("Create your team application first."))
            return redirect("teams:apply")
        if self.team.status != TeamStatus.APPROVED:
            return _not_approved_response(request, self.team)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        team = self.team
        memoranda = get_memoranda_for(team)
        context["team"] = team
        context["cards"] = [self._build_card(team, side, memoranda[side]) for side in Side.values]
        return context

    @staticmethod
    def _build_card(team: Team, side: str, memorandum: Memorandum | None) -> dict[str, Any]:
        info = deadline_info(team, side)
        active_version = memorandum.active_version if memorandum else None
        status = memorandum.status if memorandum else MemorandumStatus.NOT_SUBMITTED
        anonymity = memorandum.anonymity_status if memorandum else None
        return {
            "side": side,
            "side_label": Side(side).label,
            "memorandum": memorandum,
            "status_label": (
                memorandum.get_status_display()
                if memorandum
                else MemorandumStatus.NOT_SUBMITTED.label
            ),
            "status_badge_class": MEMORANDUM_STATUS_BADGE_CLASSES.get(status, DEFAULT_BADGE_CLASS),
            "active_version": active_version,
            "anonymity_label": (
                ANONYMITY_LABELS.get(anonymity, memorandum.get_anonymity_status_display())
                if memorandum
                else None
            ),
            "anonymity_badge_class": (
                ANONYMITY_BADGE_CLASSES.get(anonymity, DEFAULT_BADGE_CLASS) if memorandum else None
            ),
            "scan_status_label": (
                active_version.get_malware_scan_status_display() if active_version else None
            ),
            "scan_badge_class": (
                SCAN_BADGE_CLASSES.get(active_version.malware_scan_status, DEFAULT_BADGE_CLASS)
                if active_version
                else None
            ),
            "deadline": info["deadline"],
            "is_past": info["is_past"],
            "hours_left": info["hours_left"],
            "has_ai_declaration": bool(memorandum and hasattr(memorandum, "ai_declaration")),
        }


# -- Upload -------------------------------------------------------------------


class UploadView(RepresentativeRequiredMixin, View):
    """`/team/memorandums/<side>/upload/` — upload a new version (FR-MEM-002..004)."""

    template_name = "memorandums/upload.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._representative_guard(request)
        if guard is not None:
            return guard
        side = kwargs.get("side")
        if side not in Side.values:
            raise Http404(_("Unknown memorandum side."))
        self.side: str = side
        self.team = _resolve_team(request)
        if self.team is None:
            messages.info(request, _("Create your team application first."))
            return redirect("teams:apply")
        if self.team.status != TeamStatus.APPROVED:
            return _not_approved_response(request, self.team)
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        return self._render(MemorandumUploadForm())

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = MemorandumUploadForm(request.POST, request.FILES)
        if not form.is_valid():
            messages.error(
                request, _("Memorandum not uploaded — check the highlighted fields and try again.")
            )
            return self._render(form)
        try:
            memorandum = services.get_or_create_memorandum(self.team, self.side)
            version = services.upload_version(
                memorandum,
                form.cleaned_data["pdf_file"],
                form.cleaned_data["editable_file"],
                actor=request.user,
                request=request,
            )
        except services.SubmissionClosed as exc:
            messages.error(
                request, _("Upload rejected — this memorandum can no longer be submitted.")
            )
            return render(
                request,
                self.template_name,
                {
                    "team": self.team,
                    "side": self.side,
                    "side_label": Side(self.side).label,
                    "closed_message": str(exc),
                },
                status=403,
            )
        except ValidationError as exc:
            for message in exc.messages:
                form.add_error(None, message)
            messages.error(
                request, _("Memorandum not uploaded — the files did not pass validation.")
            )
            return self._render(form)
        messages.success(
            request,
            _("%(side)s memorandum uploaded — version %(version)s.")
            % {"side": Side(self.side).label, "version": version.version_number},
        )
        messages.info(
            request,
            _("The uploaded files are being scanned — the result appears on this page shortly."),
        )
        return redirect("memorandums:overview")

    def _render(self, form: MemorandumUploadForm) -> HttpResponse:
        return render(
            self.request,
            self.template_name,
            {
                "team": self.team,
                "side": self.side,
                "side_label": Side(self.side).label,
                "form": form,
            },
        )


# -- Versions -------------------------------------------------------------------


class VersionsListView(RepresentativeRequiredMixin, TemplateView):
    """`/team/memorandums/<side>/versions/` — every uploaded version (FR-MEM-004)."""

    template_name = "memorandums/versions.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._representative_guard(request)
        if guard is not None:
            return guard
        side = kwargs.get("side")
        if side not in Side.values:
            raise Http404(_("Unknown memorandum side."))
        self.side: str = side
        self.team = _resolve_team(request)
        if self.team is None:
            messages.info(request, _("Create your team application first."))
            return redirect("teams:apply")
        if self.team.status != TeamStatus.APPROVED:
            return _not_approved_response(request, self.team)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        memorandum = Memorandum.objects.filter(team=self.team, side=self.side).first()
        context["team"] = self.team
        context["side"] = self.side
        context["side_label"] = Side(self.side).label
        context["memorandum"] = memorandum
        context["versions"] = memorandum.versions.all() if memorandum else []
        return context


# -- AI declaration ---------------------------------------------------------


class AIDeclarationView(RepresentativeRequiredMixin, View):
    """`/team/memorandums/<side>/ai-declaration/` — create-or-update (FR-MEM-006)."""

    template_name = "memorandums/ai_declaration.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._representative_guard(request)
        if guard is not None:
            return guard
        side = kwargs.get("side")
        if side not in Side.values:
            raise Http404(_("Unknown memorandum side."))
        self.side: str = side
        self.team = _resolve_team(request)
        if self.team is None:
            messages.info(request, _("Create your team application first."))
            return redirect("teams:apply")
        if self.team.status != TeamStatus.APPROVED:
            return _not_approved_response(request, self.team)
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        memorandum = services.get_or_create_memorandum(self.team, self.side)
        declaration = getattr(memorandum, "ai_declaration", None)
        return self._render(AIDeclarationForm(instance=declaration))

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        memorandum = services.get_or_create_memorandum(self.team, self.side)
        declaration = getattr(memorandum, "ai_declaration", None)
        form = AIDeclarationForm(request.POST, request.FILES, instance=declaration)
        if not form.is_valid():
            messages.error(
                request, _("AI declaration not saved — check the highlighted fields and try again.")
            )
            return self._render(form)
        declaration = form.save(commit=False)
        declaration.memorandum = memorandum
        declaration.confirmed_by = request.user
        declaration.confirmed_at = timezone.now()
        declaration.save()
        messages.success(
            request, _("%(side)s AI declaration saved.") % {"side": Side(self.side).label}
        )
        return redirect("memorandums:overview")

    def _render(self, form: AIDeclarationForm) -> HttpResponse:
        return render(
            self.request,
            self.template_name,
            {
                "team": self.team,
                "side": self.side,
                "side_label": Side(self.side).label,
                "form": form,
            },
        )

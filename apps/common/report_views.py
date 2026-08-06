"""Admin reports hub, XLSX downloads, and cross-season statistics.

TZ §23 (hisobotlar), §19 (arxiv/mavsumlararo statistika read model), PLAN
tasks 88-89. Every view here is admin/superadmin only (`RoleRequiredMixin`,
TZ §18.2 — permission is always checked server-side, never just a hidden
button). The actual XLSX generation lives in `apps.common.reports`; this
module only handles HTTP plumbing (season selection, dispatch by slug,
response headers) and the read-only cross-season statistics aggregation.
"""

from __future__ import annotations

from typing import Any

from django.db.models import Count, Q
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404
from django.views import View
from django.views.generic import TemplateView

from apps.accounts.models import Roles
from apps.certificates.models import Certificate
from apps.common.permissions import RoleRequiredMixin
from apps.common.reports import REPORT_REGISTRY, get_report_spec
from apps.competitions.models import Season
from apps.institutions.models import Institution
from apps.judges.models import JudgeProfile, JudgeStatus
from apps.memorandums.models import Memorandum, MemorandumStatus
from apps.oral_rounds.models import OralRound, RoundStatus
from apps.teams.models import Team, TeamStatus

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)
XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class ReportsHubView(RoleRequiredMixin, TemplateView):
    """Season picker + a download card per report in `REPORT_REGISTRY`."""

    allowed_roles = MANAGEMENT_ROLES
    template_name = "management/reports/hub.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        seasons = Season.objects.order_by("-year")
        selected_id = self.request.GET.get("season", "").strip()
        selected = seasons.filter(pk=selected_id).first() if selected_id else seasons.first()
        context["seasons"] = seasons
        context["selected_season"] = selected
        context["reports"] = REPORT_REGISTRY
        return context


class XlsxReportView(RoleRequiredMixin, View):
    """Builds and streams one report's workbook as an .xlsx attachment.

    A season is always required (even for the season-independent judges
    report) since the download filename is `{slug}-{season.slug}.xlsx`;
    `judges_report()` simply ignores it when building the sheet.
    """

    allowed_roles = MANAGEMENT_ROLES

    def get(self, request: HttpRequest, slug: str) -> HttpResponse:
        spec = get_report_spec(slug)
        if spec is None:
            return HttpResponseBadRequest("Unknown report.")

        season_id = request.GET.get("season", "").strip()
        if not season_id:
            return HttpResponseBadRequest("Select a season.")
        season = get_object_or_404(Season, pk=season_id)

        workbook = spec.builder(season) if spec.requires_season else spec.builder()

        response = HttpResponse(content_type=XLSX_CONTENT_TYPE)
        response["Content-Disposition"] = f'attachment; filename="{slug}-{season.slug}.xlsx"'
        workbook.save(response)
        return response


def _team_status_breakdown(season: Season) -> str:
    labels = dict(TeamStatus.choices)
    counts = Team.objects.filter(season=season).values("status").annotate(n=Count("id"))
    parts = [
        f"{labels.get(row['status'], row['status'])}: {row['n']}" for row in counts if row["n"]
    ]
    return ", ".join(parts) or "—"


def _season_statistics(season: Season) -> dict[str, Any]:
    """TZ §23: mavsumlararo statistika — one row's worth of cross-season counts."""
    teams = Team.objects.filter(season=season)
    institution_ids = (
        teams.exclude(institution__isnull=True).values_list("institution_id", flat=True).distinct()
    )
    countries_count = (
        Institution.objects.filter(pk__in=institution_ids)
        .exclude(country="")
        .values("country")
        .distinct()
        .count()
    )
    judges_approved = (
        JudgeProfile.objects.filter(
            Q(written_assignments__memorandum__season=season)
            | Q(oral_rounds__oral_round__stage__season=season),
            status=JudgeStatus.APPROVED,
        )
        .distinct()
        .count()
    )
    return {
        "season": season,
        "teams_total": teams.count(),
        "team_status_breakdown": _team_status_breakdown(season),
        "countries_count": countries_count,
        "institutions_count": institution_ids.count(),
        "memorandum_submitted_count": Memorandum.objects.filter(
            season=season, status=MemorandumStatus.SUBMITTED
        ).count(),
        "judges_approved": judges_approved,
        "rounds_finalized": OralRound.objects.filter(
            stage__season=season, status=RoundStatus.FINALIZED
        ).count(),
        "certificates_issued": Certificate.objects.filter(season=season).count(),
    }


class StatisticsView(RoleRequiredMixin, TemplateView):
    """TZ §23, PLAN task 89: read-only cross-season statistics table."""

    allowed_roles = MANAGEMENT_ROLES
    template_name = "management/reports/statistics.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["rows"] = [
            _season_statistics(season) for season in Season.objects.order_by("-year")
        ]
        return context

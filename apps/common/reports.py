"""Admin XLSX report builders (TZ §23, PLAN task 88).

Every function here is pure: given a `Season` (or nothing, for the
season-independent judges report) it returns a fully populated
`openpyxl.Workbook` and performs no HTTP/permission handling — that lives in
`apps.common.report_views`. Keeping these free of request/response concerns
also makes them trivially unit-testable without going through the URL layer.

`REPORT_REGISTRY` is the single source of truth for "which reports exist";
both the reports hub template and the XLSX download view key off it so a new
report only needs to be added in one place.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from django.db.models import Count
from django.utils import timezone as dj_timezone
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet

from apps.appeals.models import Appeal
from apps.certificates.models import Certificate
from apps.competitions.models import Season
from apps.judges.models import JudgeProfile
from apps.memorandums.models import Memorandum
from apps.oral_rounds.models import OralRound
from apps.results.models import TeamSeasonResult
from apps.teams.models import Team, TeamMember
from apps.written_evaluations.models import AssignmentStatus, WrittenEvaluation
from apps.written_evaluations.services import memorandum_written_score


def _formula_safe(value):
    """XAVFSIZLIK: '=' bilan boshlanadigan matn Excel'da formula sifatida bajariladi."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return _formula_safe(value)


def _excel_safe(value: Any) -> Any:
    """Excel/openpyxl rejects timezone-aware datetimes outright; Django's are
    always tz-aware (`USE_TZ=True`, default `Asia/Tashkent` per TZ §13), so
    every datetime column needs converting to naive local time before it can
    be written to a cell.
    """
    if isinstance(value, datetime) and dj_timezone.is_aware(value):
        return dj_timezone.localtime(value).replace(tzinfo=None)
    return value


def _workbook(
    title: str,
    headers: list[str],
    rows: list[list[Any]],
    column_widths: dict[str, int] | None = None,
) -> Workbook:
    """Builds a single-sheet workbook: bold frozen header row + data rows.

    `column_widths` overrides the default header-length-based width for
    specific columns (keyed by header text) — e.g. an email address needs
    more room than the header word alone would suggest.
    """
    workbook = Workbook()
    sheet: Worksheet = workbook.active
    sheet.title = title[:31]  # Excel sheet-name length limit
    sheet.append(headers)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    sheet.freeze_panes = "A2"
    for row in rows:
        sheet.append([_excel_safe(value) for value in row])
    column_widths = column_widths or {}
    for index, header in enumerate(headers, start=1):
        width = column_widths.get(header, max(12, len(header) + 2))
        sheet.column_dimensions[sheet.cell(row=1, column=index).column_letter].width = width
    return workbook


# -- Teams / members (TZ §12.4) -------------------------------------------------


def teams_report(season: Season) -> Workbook:
    teams = (
        Team.objects.filter(season=season)
        .select_related("institution")
        .annotate(members_count=Count("members"))
        .order_by("name")
    )
    rows = [
        [
            team.name,
            team.institution.name if team.institution else "",
            team.institution.country if team.institution else "",
            team.get_status_display(),
            team.anonymous_code,
            team.members_count,
            team.submitted_at,
        ]
        for team in teams
    ]
    headers = ["Team", "Institution", "Country", "Status", "Code", "Members", "Submitted at"]
    return _workbook("Teams", headers, rows)


def members_report(season: Season) -> Workbook:
    members = (
        TeamMember.objects.filter(team__season=season)
        .select_related("team")
        .order_by("team__name", "last_name", "first_name")
    )
    rows = [
        [
            member.team.name,
            f"{member.last_name} {member.first_name}".strip(),
            member.email,
            member.get_study_level_display(),
            member.course,
        ]
        for member in members
    ]
    headers = ["Team", "Full name", "Email", "Level", "Course"]
    return _workbook("Members", headers, rows, column_widths={"Email": 28})


# -- Judges (TZ §12.5) — season-independent -------------------------------------


def judges_report() -> Workbook:
    """All judges across every season — judges are not scoped to a season."""
    judges = (
        JudgeProfile.objects.select_related("user")
        .prefetch_related("expertises")
        .order_by("user__email")
    )
    rows = []
    for judge in judges:
        expertises = ", ".join(e.get_area_display() for e in judge.expertises.all())
        written_count = judge.written_assignments.filter(status=AssignmentStatus.ASSIGNED).count()
        oral_count = judge.oral_rounds.count()
        rows.append(
            [
                judge.user.email,
                judge.get_status_display(),
                judge.organization,
                judge.country,
                expertises,
                f"{written_count}/{judge.max_written_assignments}",
                f"{oral_count}/{judge.max_oral_rounds}",
            ]
        )
    headers = [
        "Email",
        "Status",
        "Organization",
        "Country",
        "Expertise",
        "Written load",
        "Oral load",
    ]
    return _workbook("Judges", headers, rows, column_widths={"Email": 28})


# -- Memoranda / written scores (TZ §12.8, FR-WEV) ------------------------------


def memoranda_report(season: Season) -> Workbook:
    memoranda = (
        Memorandum.objects.filter(season=season)
        .select_related("team", "active_version")
        .annotate(versions_count=Count("versions"))
        .order_by("team__name", "side")
    )
    rows = [
        [
            f"{memorandum.team.anonymous_code} — {memorandum.team.name}",
            memorandum.get_side_display(),
            memorandum.get_status_display(),
            memorandum.submitted_at,
            memorandum.late_minutes,
            memorandum.penalty_points,
            memorandum.active_version.get_malware_scan_status_display()
            if memorandum.active_version
            else "",
            memorandum.get_anonymity_status_display(),
            memorandum.versions_count,
        ]
        for memorandum in memoranda
    ]
    headers = [
        "Team",
        "Side",
        "Status",
        "Submitted at",
        "Late (min)",
        "Penalty",
        "Scan status",
        "Anonymity",
        "Versions",
    ]
    return _workbook("Memoranda", headers, rows)


def written_scores_report(season: Season) -> Workbook:
    """Per memorandum: each judge's submitted total, average, penalty, final.

    Only completed (submitted, non-reassigned) evaluations count towards the
    judge columns — mirrors `apps.written_evaluations.services.memorandum_written_score`,
    which this function calls directly for the average/final so the two never drift apart.
    """
    memoranda = (
        Memorandum.objects.filter(season=season)
        .select_related("team")
        .order_by("team__name", "side")
    )
    rows = []
    for memorandum in memoranda:
        totals = list(
            WrittenEvaluation.objects.filter(
                assignment__memorandum=memorandum,
                assignment__status=AssignmentStatus.COMPLETED,
                submitted_at__isnull=False,
            )
            .order_by("submitted_at")
            .values_list("total_score", flat=True)
        )
        score = memorandum_written_score(memorandum)
        rows.append(
            [
                f"{memorandum.team.anonymous_code} — {memorandum.team.name}",
                memorandum.get_side_display(),
                totals[0] if len(totals) > 0 else None,
                totals[1] if len(totals) > 1 else None,
                score["average"],
                memorandum.penalty_points,
                score["final"],
            ]
        )
    headers = ["Team", "Side", "Judge 1 total", "Judge 2 total", "Average", "Penalty", "Final"]
    return _workbook("Written scores", headers, rows)


# -- Oral rounds (TZ FR-RND) -----------------------------------------------------


def rounds_report(season: Season) -> Workbook:
    rounds = (
        OralRound.objects.filter(stage__season=season)
        .select_related("stage", "venue", "claimant_team", "respondent_team", "winner_team")
        .order_by("stage__order", "round_number")
    )
    rows = [
        [
            round_.stage.name,
            round_.round_number,
            f"{round_.claimant_team.anonymous_code} vs {round_.respondent_team.anonymous_code}",
            round_.starts_at,
            round_.venue.name if round_.venue else "",
            round_.get_status_display(),
            round_.winner_team.anonymous_code if round_.winner_team else "",
        ]
        for round_ in rounds
    ]
    headers = ["Stage", "Round #", "Teams", "Starts at", "Venue", "Status", "Winner"]
    return _workbook("Rounds", headers, rows)


# -- Appeals (TZ §12.11) ---------------------------------------------------------


def appeals_report(season: Season) -> Workbook:
    appeals = (
        Appeal.objects.filter(season=season)
        .select_related("team", "related_team")
        .order_by("-submitted_at")
    )
    rows = [
        [
            appeal.team.anonymous_code,
            appeal.related_team.anonymous_code if appeal.related_team else "",
            appeal.get_status_display(),
            appeal.submitted_at,
            appeal.decided_at,
            appeal.decision,
        ]
        for appeal in appeals
    ]
    headers = ["Team", "Against", "Status", "Submitted at", "Decided at", "Decision"]
    return _workbook("Appeals", headers, rows)


# -- Ranking / certificates (TZ §12.12, FR-CER) ----------------------------------


def ranking_report(season: Season) -> Workbook:
    results = (
        TeamSeasonResult.objects.filter(season=season)
        .select_related("team")
        .order_by("rank", "-final_score")
    )
    rows = [
        [
            result.rank,
            f"{result.team.anonymous_code} — {result.team.name}",
            result.written_raw,
            result.written_percent,
            result.oral_raw,
            result.oral_percent,
            result.penalty_points,
            result.final_score,
            result.wins,
            result.tie_broken_by,
            result.get_status_display(),
        ]
        for result in results
    ]
    headers = [
        "Rank",
        "Team",
        "Written raw",
        "Written %",
        "Oral raw",
        "Oral %",
        "Penalty",
        "Final score",
        "Wins",
        "Tie-break",
        "Status",
    ]
    return _workbook("Ranking", headers, rows)


def certificates_report(season: Season) -> Workbook:
    certificates = Certificate.objects.filter(season=season).order_by("-issued_at")
    rows = [
        [
            certificate.serial_number,
            certificate.get_recipient_type_display(),
            certificate.recipient_name,
            certificate.team_or_institution,
            certificate.award_title,
            certificate.issued_at,
            "Valid" if certificate.is_valid else "Revoked",
        ]
        for certificate in certificates
    ]
    headers = [
        "Serial",
        "Type",
        "Recipient",
        "Team/Institution",
        "Award",
        "Issued at",
        "Status",
    ]
    return _workbook("Certificates", headers, rows)


# -- Registry ---------------------------------------------------------------------


@dataclass(frozen=True)
class ReportSpec:
    slug: str
    label: str
    builder: Callable[..., Workbook]
    requires_season: bool = True


REPORT_REGISTRY: tuple[ReportSpec, ...] = (
    ReportSpec("teams", "Teams", teams_report),
    ReportSpec("members", "Team members", members_report),
    ReportSpec("judges", "Judges", judges_report, requires_season=False),
    ReportSpec("memoranda", "Memoranda", memoranda_report),
    ReportSpec("written-scores", "Written scores", written_scores_report),
    ReportSpec("rounds", "Oral rounds", rounds_report),
    ReportSpec("appeals", "Appeals", appeals_report),
    ReportSpec("ranking", "Ranking", ranking_report),
    ReportSpec("certificates", "Certificates", certificates_report),
)


def get_report_spec(slug: str) -> ReportSpec | None:
    return next((spec for spec in REPORT_REGISTRY if spec.slug == slug), None)

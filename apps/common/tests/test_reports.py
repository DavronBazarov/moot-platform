"""Admin reports/statistics/archiving tests (TZ §23, §19, PLAN tasks 88-90).

Two groups of tests here behave differently:

* Direct builder tests (`Test*ReportBuilder`, `test_*_builder_*`) call
  `apps.common.reports` functions straight — no HTTP, no URL resolution — so
  they exercise the actual XLSX generation logic and pass regardless of
  routing.
* HTTP tests for the hub/download/statistics views use `reverse("reports:...")`.
  `apps.common.report_urls` is **not yet wired into `config/urls.py`**
  (out of this task's file ownership; mirrors `apps/results/management_urls.py`
  and `apps/oral_rounds/tests/test_management_rounds.py`). Until
  `path("", include("apps.common.report_urls"))` is added there, `reports:*`
  names won't resolve and these tests fail with `NoReverseMatch`; that is
  expected until the integration step runs.

The `ArchiveSeasonView` tests use `competitions:season_archive`, which *is*
already wired (via `apps/competitions/urls.py`, itself included in
`config/urls.py`), so those pass immediately.
"""

from __future__ import annotations

import io
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from apps.accounts.models import Roles, User
from apps.appeals.models import Appeal
from apps.certificates.models import Certificate, CertificateType
from apps.common import reports as reports_module
from apps.common.tests.helpers import email_for_role, member_email
from apps.competitions.models import SeasonStatus
from apps.competitions.services import create_season_with_defaults
from apps.institutions.models import Institution
from apps.judges.models import ExpertiseArea, JudgeExpertise, JudgeProfile, JudgeStatus
from apps.memorandums.models import (
    AnonymityStatus,
    Memorandum,
    MemorandumStatus,
    MemorandumVersion,
    ScanStatus,
    Side,
)
from apps.oral_rounds.models import OralRound, RoundStage, RoundStatus, StageType
from apps.results.models import ResultStatus, TeamSeasonResult
from apps.teams.models import Team, TeamMember, TeamStatus
from apps.teams.services import submit_team
from apps.written_evaluations.models import AssignmentStatus, WrittenAssignment, WrittenEvaluation

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"  # noqa: S105 — test fixture, not a real secret


def _make_user(role: str) -> User:
    # Manzil TASDIQLANGAN: tasdiqlanmagan hisob ariza topshira olmaydi
    # (FR-AUTH-002).
    return User.objects.create_user(
        email=email_for_role(role),
        password=PASSWORD,
        role=role,
        email_verified_at=timezone.now(),
    )


def _build_full_season(settings, tmp_path, *, year: int = 2026, slug: str = "s26-reports"):
    """One season with a full pipeline: team, judge, memorandum + scores,
    oral round, appeal, ranking result, certificate — enough for every
    report builder to have at least one row to render.
    """
    settings.MEDIA_ROOT = tmp_path
    season = create_season_with_defaults(name=f"S{year}", year=year, slug=slug)

    institution = Institution.objects.create(name="Tashkent State University of Law", country="UZ")
    rep = _make_user(Roles.TEAM)
    team = Team.objects.create(
        season=season,
        institution=institution,
        name="Falcon Team",
        representative_user=rep,
        status=TeamStatus.APPROVED,
        anonymous_code="IDL-2026-A0001",
        submitted_at=timezone.now(),
    )
    member = TeamMember.objects.create(
        team=team, first_name="Alice", last_name="Anderson", email=member_email(), course=3
    )

    judge_user_a = _make_user(Roles.JUDGE)
    judge_user_b = _make_user(Roles.JUDGE)
    judge_a = JudgeProfile.objects.create(
        user=judge_user_a, status=JudgeStatus.APPROVED, organization="Law Firm A", country="UZ"
    )
    judge_b = JudgeProfile.objects.create(
        user=judge_user_b, status=JudgeStatus.APPROVED, organization="Law Firm B", country="KZ"
    )
    JudgeExpertise.objects.create(judge=judge_a, area=ExpertiseArea.DIGITAL_LAW)

    memorandum = Memorandum.objects.create(
        season=season,
        team=team,
        side=Side.CLAIMANT,
        status=MemorandumStatus.SUBMITTED,
        submitted_at=timezone.now(),
        late_minutes=15,
        penalty_points=Decimal("1.00"),
        anonymity_status=AnonymityStatus.PASSED,
    )
    version = MemorandumVersion.objects.create(
        memorandum=memorandum,
        version_number=1,
        pdf_file=SimpleUploadedFile("memo.pdf", b"%PDF"),
        editable_file=SimpleUploadedFile("memo.docx", b"PK"),
        original_pdf_name="memo.pdf",
        original_editable_name="memo.docx",
        malware_scan_status=ScanStatus.CLEAN,
        is_active=True,
    )
    memorandum.active_version = version
    memorandum.save(update_fields=["active_version"])

    assignment_a = WrittenAssignment.objects.create(
        memorandum=memorandum, judge=judge_a, status=AssignmentStatus.COMPLETED
    )
    assignment_b = WrittenAssignment.objects.create(
        memorandum=memorandum, judge=judge_b, status=AssignmentStatus.COMPLETED
    )
    WrittenEvaluation.objects.create(
        assignment=assignment_a, total_score=Decimal("27.00"), submitted_at=timezone.now()
    )
    WrittenEvaluation.objects.create(
        assignment=assignment_b, total_score=Decimal("23.00"), submitted_at=timezone.now()
    )

    stage = RoundStage.objects.create(season=season, name="Final", order=1, type=StageType.FINAL)
    oral_round = OralRound.objects.create(
        stage=stage,
        round_number=1,
        claimant_team=team,
        respondent_team=team,
        status=RoundStatus.FINALIZED,
        winner_team=team,
        starts_at=timezone.now(),
    )

    Appeal.objects.create(
        season=season, team=team, description="Disputed a formal violation, not a judge's score."
    )

    TeamSeasonResult.objects.create(
        season=season,
        team=team,
        written_raw=Decimal("25.00"),
        written_percent=Decimal("83.33"),
        oral_raw=Decimal("60.00"),
        oral_percent=Decimal("80.00"),
        final_score=Decimal("81.00"),
        rank=1,
        status=ResultStatus.APPROVED,
    )

    Certificate.objects.create(
        season=season,
        recipient_type=CertificateType.PARTICIPANT,
        recipient_name="Alice Anderson",
        serial_number=f"CERT-{slug}-0001",
        verification_code=f"VERIFY-{slug}-0001",
        pdf_file=SimpleUploadedFile("cert.pdf", b"%PDF"),
    )

    return {
        "season": season,
        "team": team,
        "member": member,
        "judge_a": judge_a,
        "judge_b": judge_b,
        "memorandum": memorandum,
        "oral_round": oral_round,
    }


# -- Direct builder tests (no HTTP, no URL wiring needed) -----------------------------


def test_teams_report_builder(settings, tmp_path):
    ctx = _build_full_season(settings, tmp_path)
    workbook = reports_module.teams_report(ctx["season"])
    sheet = workbook.active
    assert [c.value for c in sheet[1]] == [
        "Team",
        "Institution",
        "Country",
        "Status",
        "Code",
        "Members",
        "Submitted at",
    ]
    row = [c.value for c in sheet[2]]
    assert row[0] == "Falcon Team"
    assert row[1] == "Tashkent State University of Law"
    assert row[4] == "IDL-2026-A0001"
    assert row[5] == 1


def test_members_report_builder(settings, tmp_path):
    ctx = _build_full_season(settings, tmp_path)
    workbook = reports_module.members_report(ctx["season"])
    sheet = workbook.active
    assert sheet.max_row == 2
    assert [c.value for c in sheet[2]][:3] == [
        "Falcon Team",
        "Anderson Alice",
        ctx["member"].email,
    ]


def test_judges_report_builder_is_season_independent(settings, tmp_path):
    ctx = _build_full_season(settings, tmp_path)
    workbook = reports_module.judges_report()
    sheet = workbook.active
    assert [c.value for c in sheet[1]][:2] == ["Email", "Status"]
    emails = {sheet.cell(row=r, column=1).value for r in range(2, sheet.max_row + 1)}
    assert {ctx["judge_a"].user.email, ctx["judge_b"].user.email}.issubset(emails)


def test_memoranda_report_builder(settings, tmp_path):
    ctx = _build_full_season(settings, tmp_path)
    workbook = reports_module.memoranda_report(ctx["season"])
    sheet = workbook.active
    row = [c.value for c in sheet[2]]
    assert row[0] == "IDL-2026-A0001 — Falcon Team"
    assert row[1] == "Claimant"
    assert row[4] == 15  # late minutes
    assert row[6] == "Clean"  # scan status
    assert row[8] == 1  # versions count


def test_written_scores_report_builder(settings, tmp_path):
    ctx = _build_full_season(settings, tmp_path)
    workbook = reports_module.written_scores_report(ctx["season"])
    sheet = workbook.active
    row = [c.value for c in sheet[2]]
    assert {row[2], row[3]} == {Decimal("27.00"), Decimal("23.00")}
    assert row[4] == Decimal("25.00")  # average
    assert row[5] == Decimal("1.00")  # penalty
    assert row[6] == Decimal("24.00")  # final = average - penalty


def test_rounds_report_builder(settings, tmp_path):
    ctx = _build_full_season(settings, tmp_path)
    workbook = reports_module.rounds_report(ctx["season"])
    sheet = workbook.active
    row = [c.value for c in sheet[2]]
    assert row[0] == "Final"
    assert row[5] == "Finalized"
    assert row[6] == "IDL-2026-A0001"  # winner code


def test_appeals_report_builder(settings, tmp_path):
    ctx = _build_full_season(settings, tmp_path)
    workbook = reports_module.appeals_report(ctx["season"])
    sheet = workbook.active
    assert sheet.max_row == 2
    assert sheet.cell(row=2, column=1).value == "IDL-2026-A0001"


def test_ranking_report_builder(settings, tmp_path):
    ctx = _build_full_season(settings, tmp_path)
    workbook = reports_module.ranking_report(ctx["season"])
    sheet = workbook.active
    row = [c.value for c in sheet[2]]
    assert row[0] == 1  # rank
    assert row[7] == Decimal("81.00")  # final score


def test_certificates_report_builder(settings, tmp_path):
    ctx = _build_full_season(settings, tmp_path)
    workbook = reports_module.certificates_report(ctx["season"])
    sheet = workbook.active
    row = [c.value for c in sheet[2]]
    assert row[0].startswith("CERT-")
    # "Email" ustuni olib tashlangan — holat endi 7-emas, 6-ustun (0 dan).
    assert [c.value for c in sheet[1]] == [
        "Serial",
        "Type",
        "Recipient",
        "Team/Institution",
        "Award",
        "Issued at",
        "Status",
    ]
    assert row[6] == "Valid"


def test_report_registry_slugs_are_unique_and_dispatchable():
    slugs = [spec.slug for spec in reports_module.REPORT_REGISTRY]
    assert len(slugs) == len(set(slugs))
    for slug in slugs:
        assert reports_module.get_report_spec(slug) is not None
    assert reports_module.get_report_spec("does-not-exist") is None


# -- HTTP tests: reports hub / download / statistics -----------------------------------
# (require apps.common.report_urls wired into config/urls.py — see module docstring)


def test_reports_hub_admin_allowed(client, settings, tmp_path):
    ctx = _build_full_season(settings, tmp_path)
    admin = _make_user(Roles.ADMIN)
    client.force_login(admin)

    response = client.get(reverse("reports:hub"), {"season": str(ctx["season"].pk)})

    assert response.status_code == 200


def test_reports_hub_team_forbidden(client, settings, tmp_path):
    _build_full_season(settings, tmp_path)
    team_user = _make_user(Roles.TEAM)
    client.force_login(team_user)

    response = client.get(reverse("reports:hub"))

    assert response.status_code == 403


def test_download_teams_report_returns_xlsx(client, settings, tmp_path):
    ctx = _build_full_season(settings, tmp_path)
    admin = _make_user(Roles.ADMIN)
    client.force_login(admin)

    response = client.get(
        reverse("reports:download", kwargs={"slug": "teams"}), {"season": str(ctx["season"].pk)}
    )

    assert response.status_code == 200
    assert response["Content-Type"] == (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert response["Content-Disposition"] == (
        f'attachment; filename="teams-{ctx["season"].slug}.xlsx"'
    )
    assert response.content  # non-empty body

    workbook = load_workbook(io.BytesIO(response.content))
    sheet = workbook.active
    assert [c.value for c in sheet[1]] == [
        "Team",
        "Institution",
        "Country",
        "Status",
        "Code",
        "Members",
        "Submitted at",
    ]


def test_download_unknown_slug_is_bad_request(client, settings, tmp_path):
    ctx = _build_full_season(settings, tmp_path)
    admin = _make_user(Roles.ADMIN)
    client.force_login(admin)

    response = client.get(
        reverse("reports:download", kwargs={"slug": "not-a-report"}),
        {"season": str(ctx["season"].pk)},
    )

    assert response.status_code == 400


def test_statistics_page_renders_counts(client, settings, tmp_path):
    ctx = _build_full_season(settings, tmp_path)
    admin = _make_user(Roles.ADMIN)
    client.force_login(admin)

    response = client.get(reverse("reports:statistics"))

    assert response.status_code == 200
    rows = {row["season"].pk: row for row in response.context["rows"]}
    row = rows[ctx["season"].pk]
    assert row["teams_total"] == 1
    assert row["countries_count"] == 1
    assert row["institutions_count"] == 1
    assert row["memorandum_submitted_count"] == 1
    assert row["judges_approved"] == 2
    assert row["rounds_finalized"] == 1
    assert row["certificates_issued"] == 1


# -- Archive season (wired via apps/competitions/urls.py — passes unconditionally) -----


def test_archive_view_flips_status_and_blocks_further_submission(client):
    season = create_season_with_defaults(
        name="Archivable", year=2027, slug="s27-archive", is_current=True
    )
    admin = _make_user(Roles.ADMIN)
    client.force_login(admin)

    response = client.post(
        reverse("competitions:season_archive", kwargs={"pk": season.pk}), follow=True
    )

    assert response.status_code == 200
    season.refresh_from_db()
    assert season.status == SeasonStatus.ARCHIVED
    assert not season.is_current

    rep = _make_user(Roles.TEAM)
    team = Team.objects.create(
        season=season,
        name="Late Team",
        representative_user=rep,
        status=TeamStatus.DRAFT,
        consent_confirmed=True,
    )
    with pytest.raises(ValidationError, match="archived"):
        submit_team(team, actor=rep)


def test_archive_requires_admin_role(client):
    season = create_season_with_defaults(name="NoAccess", year=2028, slug="s28-archive")
    team_user = _make_user(Roles.TEAM)
    client.force_login(team_user)

    response = client.post(reverse("competitions:season_archive", kwargs={"pk": season.pk}))

    assert response.status_code == 403
    season.refresh_from_db()
    assert season.status != SeasonStatus.ARCHIVED

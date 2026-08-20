"""Admin memorandum-monitoring UI tests (TZ FR-MEM-005..009, BR-PEN-002, §23).

Uses the real `config.urls` (ROOT_URLCONF) — no `pytest.mark.urls` override.
`apps.memorandums.management_urls` is not yet wired into `config/urls.py`
(that file is owned by another agent/integration step — see the docstring in
`apps/memorandums/management_urls.py`). Until
`path("", include("apps.memorandums.management_urls"))` is added there, the
`memorandums_mgmt:*` names won't resolve and these tests will fail with
`NoReverseMatch`; that's expected until the integration step runs.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.audit.models import AuditLog
from apps.common.tests.helpers import ADMIN_PREFIX, REP_PREFIX, member_phone, next_phone
from apps.competitions.models import DeadlineType, SeasonDeadline
from apps.competitions.services import create_season_with_defaults
from apps.institutions.models import Institution
from apps.memorandums import services
from apps.memorandums.models import AnonymityStatus, MemorandumStatus, Side
from apps.notifications.models import Notification
from apps.teams.models import Team, TeamMember, TeamStatus

pytestmark = pytest.mark.django_db

CODE = "IDL-2026-A0001"
PASSWORD = "correct-horse-battery"


@pytest.fixture
def season():
    return create_season_with_defaults(name="Season 2026", year=2026, slug="season-2026-mem")


@pytest.fixture
def admin(client) -> User:
    user = User.objects.create_user(
        phone=next_phone(ADMIN_PREFIX), password=PASSWORD, role=Roles.ADMIN
    )
    client.force_login(user)
    return user


def make_approved_team(season, name="Digital Eagles", code=CODE) -> Team:
    rep = User.objects.create_user(phone=next_phone(REP_PREFIX), password=PASSWORD, role=Roles.TEAM)
    uni = Institution.get_or_create_by_name("Tashkent State University of Law")
    team = Team.objects.create(
        season=season,
        name=name,
        representative_user=rep,
        institution=uni,
        status=TeamStatus.APPROVED,
        anonymous_code=code,
    )
    TeamMember.objects.create(
        team=team, first_name="Aziz", last_name="Karimov", phone=member_phone()
    )
    return team


def pdf(code: str = CODE, name: str | None = None) -> SimpleUploadedFile:
    return SimpleUploadedFile(name or f"{code}-claimant.pdf", b"%PDF-1.4 content")


def docx(code: str = CODE, name: str | None = None) -> SimpleUploadedFile:
    return SimpleUploadedFile(name or f"{code}-claimant.docx", b"PK\x03\x04 docx-bytes")


def set_deadline(season, minutes_from_now: int, side=DeadlineType.CLAIMANT_MEMORANDUM):
    return SeasonDeadline.objects.create(
        season=season, type=side, ends_at=timezone.now() + timedelta(minutes=minutes_from_now)
    )


def _silence_metadata_checks(monkeypatch) -> None:
    """The scan Celery task runs eagerly in tests; metadata checkers open real
    PDF/DOCX parsers that choke on the tiny fake bytes used here — stub them
    out so uploads reliably reach `AnonymityStatus.PASSED`."""
    from apps.memorandums import tasks

    monkeypatch.setattr(tasks, "_check_pdf_metadata", lambda f, w: [])
    monkeypatch.setattr(tasks, "_check_docx_metadata", lambda f, w: [])


# -- Access control --------------------------------------------------------------


def test_admin_sees_memorandum_list(client, admin, season, monkeypatch):
    _silence_metadata_checks(monkeypatch)
    team = make_approved_team(season)
    set_deadline(team.season, 60)
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)

    response = client.get(reverse("memorandums_mgmt:list"))

    assert response.status_code == 200
    assert CODE in response.content.decode()


def test_team_role_forbidden_on_list(client, season):
    team_user = User.objects.create_user(
        phone=next_phone(REP_PREFIX), password=PASSWORD, role=Roles.TEAM
    )
    client.force_login(team_user)

    response = client.get(reverse("memorandums_mgmt:list"))

    assert response.status_code == 403


def test_team_role_forbidden_on_detail(client, season):
    team = make_approved_team(season)
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    other = User.objects.create_user(
        phone=next_phone(REP_PREFIX), password=PASSWORD, role=Roles.TEAM
    )
    client.force_login(other)

    response = client.get(reverse("memorandums_mgmt:detail", args=[memorandum.pk]))

    assert response.status_code == 403


# -- Detail & versions -------------------------------------------------------------


def test_detail_shows_versions(client, admin, season, monkeypatch):
    _silence_metadata_checks(monkeypatch)
    team = make_approved_team(season)
    set_deadline(team.season, 60)
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)
    services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)

    response = client.get(reverse("memorandums_mgmt:detail", args=[memorandum.pk]))

    assert response.status_code == 200
    body = response.content.decode()
    assert "Versions (2)" in body


# -- Penalty override (BR-PEN-002) --------------------------------------------------


def test_penalty_override_with_reason_works(client, admin, season, monkeypatch):
    _silence_metadata_checks(monkeypatch)
    team = make_approved_team(season)
    set_deadline(team.season, -90)  # late submission
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)

    response = client.post(
        reverse("memorandums_mgmt:penalty", args=[memorandum.pk]),
        {"points": "1", "reason": "borderline case"},
    )

    assert response.status_code == 302
    memorandum.refresh_from_db()
    assert memorandum.penalty_points == Decimal("1")
    assert memorandum.penalty_overridden
    assert AuditLog.objects.filter(action="memorandum.penalty_overridden").exists()


def test_penalty_override_without_reason_errors(client, admin, season, monkeypatch):
    _silence_metadata_checks(monkeypatch)
    team = make_approved_team(season)
    set_deadline(team.season, -90)
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)
    memorandum.refresh_from_db()
    original_penalty = memorandum.penalty_points

    response = client.post(
        reverse("memorandums_mgmt:penalty", args=[memorandum.pk]),
        {"points": "1", "reason": ""},
    )

    assert response.status_code == 302
    memorandum.refresh_from_db()
    assert memorandum.penalty_points == original_penalty
    assert not memorandum.penalty_overridden


# -- Late exception reinstates a disqualified memorandum (FR-MEM-008) --------------


def test_exception_reinstates_disqualified_memorandum(client, admin, season, monkeypatch):
    _silence_metadata_checks(monkeypatch)
    team = make_approved_team(season)
    set_deadline(team.season, -60 * 25)  # 25 hours late — past the 24h hard cutoff
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    with pytest.raises(services.SubmissionClosed):
        services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)
    memorandum.refresh_from_db()
    team.refresh_from_db()
    assert memorandum.status == MemorandumStatus.DISQUALIFIED
    assert team.written_stage_disqualified

    response = client.post(
        reverse("memorandums_mgmt:exception", args=[memorandum.pk]),
        {"reason": "documented platform outage"},
    )

    assert response.status_code == 302
    memorandum.refresh_from_db()
    team.refresh_from_db()
    assert memorandum.late_exception_granted
    assert not team.written_stage_disqualified
    assert memorandum.status != MemorandumStatus.DISQUALIFIED
    assert AuditLog.objects.filter(action="memorandum.late_exception_granted").exists()

    # The team can now actually submit.
    version = services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)
    assert version.version_number == 1
    memorandum.refresh_from_db()
    assert memorandum.status == MemorandumStatus.SUBMITTED


def test_exception_without_reason_errors(client, admin, season):
    team = make_approved_team(season)
    set_deadline(team.season, -60 * 25)
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    with pytest.raises(services.SubmissionClosed):
        services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)
    memorandum.refresh_from_db()

    response = client.post(
        reverse("memorandums_mgmt:exception", args=[memorandum.pk]),
        {"reason": ""},
    )

    assert response.status_code == 302
    memorandum.refresh_from_db()
    assert not memorandum.late_exception_granted
    assert memorandum.status == MemorandumStatus.DISQUALIFIED


# -- Anonymity status (FR-MEM-005) ---------------------------------------------------


def test_anonymity_status_flip(client, admin, season, monkeypatch):
    _silence_metadata_checks(monkeypatch)
    team = make_approved_team(season)
    set_deadline(team.season, 60)
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)
    memorandum.refresh_from_db()
    assert memorandum.anonymity_status == AnonymityStatus.PASSED

    response = client.post(
        reverse("memorandums_mgmt:anonymity", args=[memorandum.pk]),
        {"status": "flagged", "reason": "suspicious filename pattern"},
    )

    assert response.status_code == 302
    memorandum.refresh_from_db()
    assert memorandum.anonymity_status == AnonymityStatus.FLAGGED
    assert AuditLog.objects.filter(action="memorandum.anonymity_status_changed").exists()


# -- Outage mode: deadline extension for all (FR-MEM-009) --------------------------


def test_deadline_extension_page_renders(client, admin, season):
    response = client.get(reverse("memorandums_mgmt:deadline-extension"))

    assert response.status_code == 200
    assert "every approved team" in response.content.decode()


def test_deadline_extension_updates_deadline_and_notifies_teams(client, admin, season):
    deadline = set_deadline(season, -30)
    make_approved_team(season, name="Team A", code="IDL-2026-A0001")
    make_approved_team(season, name="Team B", code="IDL-2026-B0002")
    Notification.objects.all().delete()
    new_end = timezone.now() + timedelta(hours=6)
    # The form parses a naive "datetime-local" string in the current (project)
    # timezone, so it must be localized before formatting, not just stringified.
    local_new_end = timezone.localtime(new_end)

    response = client.post(
        reverse("memorandums_mgmt:deadline-extension"),
        {
            "season": str(season.pk),
            "deadline_type": DeadlineType.CLAIMANT_MEMORANDUM,
            "new_ends_at": local_new_end.strftime("%Y-%m-%dT%H:%M"),
            "reason": "confirmed platform outage",
        },
    )

    assert response.status_code == 302
    deadline.refresh_from_db()
    assert abs((deadline.ends_at - new_end).total_seconds()) < 60
    assert AuditLog.objects.filter(action="deadline.extended_for_all").exists()
    assert Notification.objects.count() == 2  # both approved teams notified simultaneously

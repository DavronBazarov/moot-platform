"""Tests for the team-facing memorandum UI (TZ FR-MEM-001..008, §15.2).

`apps.memorandums.urls` is not yet wired into `config/urls.py` (out of this app's
ownership — see the note at the top of `apps.memorandums.urls`). These tests use
the real `config.urls` (no `pytest.mark.urls` override); once that one-line
`include()` lands, the whole suite exercises the real request/response cycle.
"""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.competitions.models import DeadlineType, SeasonDeadline
from apps.competitions.services import create_season_with_defaults
from apps.institutions.models import Institution
from apps.memorandums import tasks
from apps.memorandums.models import AIDeclaration, Memorandum, MemorandumStatus, Side
from apps.teams.models import Team, TeamStatus

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"
CODE_A = "IDL-2026-A0001"
CODE_B = "IDL-2026-B0002"


# -- Fixtures -----------------------------------------------------------------


@pytest.fixture(autouse=True)
def _clean_metadata_checks(monkeypatch):
    """No real PDF/DOCX metadata scanning needed for these UI tests."""
    monkeypatch.setattr(tasks, "_check_pdf_metadata", lambda f, w: [])
    monkeypatch.setattr(tasks, "_check_docx_metadata", lambda f, w: [])


@pytest.fixture
def season():
    return create_season_with_defaults(name="S26", year=2026, slug="s26", is_current=True)


def _make_team(season, *, email: str, code: str, name: str, status=TeamStatus.APPROVED) -> Team:
    rep = User.objects.create_user(email=email, password=PASSWORD, role=Roles.TEAM)
    rep.mark_email_verified()
    uni = Institution.get_or_create_by_name(f"University of {name}")
    return Team.objects.create(
        season=season,
        name=name,
        representative_user=rep,
        contact_email=email,
        institution=uni,
        status=status,
        anonymous_code=code,
    )


@pytest.fixture
def team(season):
    return _make_team(season, email="rep-a@example.com", code=CODE_A, name="Eagles")


@pytest.fixture
def logged_in(client, team):
    client.force_login(team.representative_user)
    return team


def set_deadline(season, minutes_from_now: int, side=DeadlineType.CLAIMANT_MEMORANDUM):
    return SeasonDeadline.objects.create(
        season=season,
        type=side,
        ends_at=timezone.now() + timedelta(minutes=minutes_from_now),
    )


def pdf(code=CODE_A, name=None):
    return SimpleUploadedFile(name or f"{code}-claimant.pdf", b"%PDF-1.4 content")


def docx(code=CODE_A, name=None):
    return SimpleUploadedFile(name or f"{code}-claimant.docx", b"PK\x03\x04 docx-bytes")


# -- Overview: approved teams only --------------------------------------------


def test_overview_requires_approved_team(client, season):
    team = _make_team(
        season,
        email="rep-draft@example.com",
        code="IDL-2026-C0003",
        name="Draft",
        status=TeamStatus.SUBMITTED,
    )
    client.force_login(team.representative_user)

    response = client.get(reverse("memorandums:overview"))

    assert response.status_code == 403
    assert "memorandums/not_approved.html" in [t.name for t in response.templates if t.name]


def test_overview_shows_not_submitted_cards_for_new_team(client, logged_in):
    response = client.get(reverse("memorandums:overview"))
    assert response.status_code == 200
    cards = {card["side"]: card for card in response.context["cards"]}
    assert cards[Side.CLAIMANT]["memorandum"] is None
    assert cards[Side.CLAIMANT]["status_label"] == "Not Submitted"


# -- Upload happy path ----------------------------------------------------------


def test_upload_on_time_creates_version_and_redirects(client, season, logged_in):
    set_deadline(season, 60)

    response = client.post(
        reverse("memorandums:upload", args=[Side.CLAIMANT]),
        {"pdf_file": pdf(), "editable_file": docx()},
        follow=True,
    )

    assert response.status_code == 200
    assert response.redirect_chain[-1][0] == reverse("memorandums:overview")
    messages = [str(m) for m in response.context["messages"]]
    assert any("version 1" in m for m in messages)

    memorandum = Memorandum.objects.get(team=logged_in, side=Side.CLAIMANT)
    assert memorandum.status == MemorandumStatus.SUBMITTED
    assert memorandum.versions.count() == 1
    assert memorandum.late_minutes == 0


# -- Late upload shows penalty message -----------------------------------------


def test_late_upload_shows_penalty_message(client, season, logged_in):
    set_deadline(season, -90)  # 1.5 hours late

    response = client.post(
        reverse("memorandums:upload", args=[Side.CLAIMANT]),
        {"pdf_file": pdf(), "editable_file": docx()},
        follow=True,
    )

    assert response.status_code == 200
    memorandum = Memorandum.objects.get(team=logged_in, side=Side.CLAIMANT)
    assert memorandum.late_minutes == 90
    assert memorandum.penalty_points == Decimal("3.00")

    overview = client.get(reverse("memorandums:overview"))
    content = overview.content.decode()
    assert "90 minutes late" in content


# -- 24h rule: SubmissionClosed banner, no form --------------------------------


def test_upload_after_24h_shows_submission_closed_banner(client, season, logged_in):
    set_deadline(season, -60 * 25)  # 25 hours late

    response = client.post(
        reverse("memorandums:upload", args=[Side.CLAIMANT]),
        {"pdf_file": pdf(), "editable_file": docx()},
    )

    assert response.status_code == 403
    assert "form" not in response.context
    content = response.content.decode()
    assert "disqualified" in content.lower() or "closed" in content.lower()

    logged_in.refresh_from_db()
    memorandum = Memorandum.objects.get(team=logged_in, side=Side.CLAIMANT)
    assert memorandum.status == MemorandumStatus.DISQUALIFIED
    assert memorandum.versions.count() == 0


# -- Invalid side is rejected, not resolved from URL as an id -------------------


def test_unknown_side_is_404(client, logged_in):
    response = client.get(reverse("memorandums:upload", args=["defendant"]))
    assert response.status_code == 404


# -- Versions list --------------------------------------------------------------


def test_versions_page_lists_uploads(client, season, logged_in):
    set_deadline(season, 60)
    client.post(
        reverse("memorandums:upload", args=[Side.CLAIMANT]),
        {"pdf_file": pdf(), "editable_file": docx()},
    )
    client.post(
        reverse("memorandums:upload", args=[Side.CLAIMANT]),
        {"pdf_file": pdf(), "editable_file": docx()},
    )

    response = client.get(reverse("memorandums:versions", args=[Side.CLAIMANT]))

    assert response.status_code == 200
    versions = list(response.context["versions"])
    assert [v.version_number for v in versions] == [2, 1]


# -- AI declaration: create-or-update ------------------------------------------


def test_ai_declaration_create_and_update(client, logged_in):
    url = reverse("memorandums:ai-declaration", args=[Side.CLAIMANT])

    response = client.post(
        url,
        {
            "used_ai": "on",
            "tools": "ChatGPT",
            "purpose": "Research assistance",
            "usage_description": "Used to summarize case law.",
        },
        follow=True,
    )
    assert response.status_code == 200
    memorandum = Memorandum.objects.get(team=logged_in, side=Side.CLAIMANT)
    declaration = AIDeclaration.objects.get(memorandum=memorandum)
    assert declaration.used_ai is True
    assert declaration.confirmed_by == logged_in.representative_user
    assert declaration.confirmed_at is not None

    first_confirmed_at = declaration.confirmed_at
    response = client.post(
        url,
        {
            "used_ai": "",
            "tools": "",
            "purpose": "",
            "usage_description": "Not used after all.",
        },
        follow=True,
    )
    assert response.status_code == 200
    assert AIDeclaration.objects.filter(memorandum=memorandum).count() == 1
    declaration.refresh_from_db()
    assert declaration.used_ai is False
    assert declaration.usage_description == "Not used after all."
    assert declaration.confirmed_at >= first_confirmed_at


# -- Cross-team isolation: never resolve a memorandum from the URL --------------


def test_two_teams_upload_independently_under_the_same_url(client, season):
    team_a = _make_team(season, email="rep-a2@example.com", code=CODE_A, name="Eagles2")
    team_b = _make_team(season, email="rep-b@example.com", code=CODE_B, name="Falcons")
    set_deadline(season, 60)

    client.force_login(team_a.representative_user)
    client.post(
        reverse("memorandums:upload", args=[Side.CLAIMANT]),
        {"pdf_file": pdf(CODE_A), "editable_file": docx(CODE_A)},
    )
    client.logout()

    client.force_login(team_b.representative_user)
    client.post(
        reverse("memorandums:upload", args=[Side.CLAIMANT]),
        {"pdf_file": pdf(CODE_B), "editable_file": docx(CODE_B)},
    )

    memo_a = Memorandum.objects.get(team=team_a, side=Side.CLAIMANT)
    memo_b = Memorandum.objects.get(team=team_b, side=Side.CLAIMANT)
    assert memo_a.pk != memo_b.pk
    assert memo_a.versions.count() == 1
    assert memo_b.versions.count() == 1

    # Team B's version list must never include team A's version.
    versions_response = client.get(reverse("memorandums:versions", args=[Side.CLAIMANT]))
    shown = {v.pk for v in versions_response.context["versions"]}
    assert shown == {memo_b.active_version_id}


def test_foreign_team_cannot_download_another_teams_version(client, season):
    team_a = _make_team(season, email="rep-a3@example.com", code=CODE_A, name="Eagles3")
    team_b = _make_team(season, email="rep-b2@example.com", code=CODE_B, name="Falcons2")
    set_deadline(season, 60)

    client.force_login(team_a.representative_user)
    client.post(
        reverse("memorandums:upload", args=[Side.CLAIMANT]),
        {"pdf_file": pdf(CODE_A), "editable_file": docx(CODE_A)},
    )
    memo_a = Memorandum.objects.get(team=team_a, side=Side.CLAIMANT)
    version = memo_a.active_version
    assert version is not None
    client.logout()

    client.force_login(team_b.representative_user)
    # `PermissionDenied` is a handled exception in Django's request cycle (see
    # `test_judge_gets_403_on_team_dashboard` in apps.teams.tests for the same
    # pattern) — it surfaces as a 403 response, not a raised exception here.
    response = client.get(reverse("memorandum_files:version-file", args=[version.pk, "pdf"]))
    assert response.status_code == 403

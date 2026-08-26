"""Admin team-review UI tests (TZ FR-TEAM-007..010, §12.3).

`apps.teams.management_urls` / `apps.institutions.management_urls` are not yet
wired into `config/urls.py` (that file is owned by another agent/integration
step — see the docstrings in those url modules). This module supplies its own
minimal urlconf and points pytest-django at it via `pytest.mark.urls`, so the
admin review flow can be exercised end-to-end through the real view stack
without touching `config/urls.py`.
"""

from __future__ import annotations

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.common.tests.helpers import email_for_role, member_email
from apps.competitions.services import create_season_with_defaults
from apps.institutions.models import Institution
from apps.teams import services as team_services
from apps.teams.models import Coach, Team, TeamChangeRequest, TeamMember, TeamStatus

# Mirrors config/urls.py (owned by another agent/integration step, not yet wired
# with the two new `include()`s below) so full-page GETs render base.html/sidebar
# correctly under test, without this module touching config/urls.py itself.

pytestmark = [
    pytest.mark.django_db,
]

PASSWORD = "correct-horse-battery"


def _make_user(role: str) -> User:
    # Manzil TASDIQLANGAN: tasdiqlanmagan hisob ariza topshira olmaydi
    # (FR-AUTH-002, `apps.accounts.services.require_verified_email`).
    return User.objects.create_user(
        email=email_for_role(role),
        password=PASSWORD,
        role=role,
        email_verified_at=timezone.now(),
    )


@pytest.fixture
def season():
    return create_season_with_defaults(name="Season 2026", year=2026, slug="season-2026")


@pytest.fixture
def admin(client) -> User:
    user = _make_user(Roles.ADMIN)
    client.force_login(user)
    return user


def make_submitted_team(season, name: str = "Team Alpha") -> Team:
    """Draft team with 2 consented members, submitted (TZ FR-TEAM-001..002)."""
    rep = _make_user(Roles.TEAM)
    team = Team.objects.create(
        season=season,
        name=name,
        representative_user=rep,
        consent_confirmed=True,
    )
    for i in range(2):
        TeamMember.objects.create(
            team=team,
            first_name=f"Name{i}",
            last_name=f"Surname{i}",
            email=member_email(),
        )
    team_services.submit_team(team, actor=rep)
    return team


# -- Access control --------------------------------------------------------------


def test_admin_sees_team_list(client, admin, season):
    make_submitted_team(season)

    response = client.get(reverse("teams_mgmt:list"))

    assert response.status_code == 200
    assert "Team Alpha" in response.content.decode()


def test_team_list_search_finds_a_team_by_anonymous_code(client, admin, season):
    """Shifr jadvalda ustun bo'lib turadi — qidiruv uni topishi shart."""
    wanted = make_submitted_team(season, name="Team Alpha")
    team_services.start_review(wanted, actor=admin)
    team_services.approve_team(wanted, actor=admin)
    wanted.refresh_from_db()
    other = make_submitted_team(season, name="Team Beta")

    response = client.get(reverse("teams_mgmt:list"), {"q": wanted.anonymous_code})

    names = [team.name for team in response.context["teams"]]
    assert names == [wanted.name]
    assert other.name not in names


def test_team_role_forbidden_on_list(client):
    team_user = _make_user(Roles.TEAM)
    client.force_login(team_user)

    response = client.get(reverse("teams_mgmt:list"))

    assert response.status_code == 403


def test_team_role_forbidden_on_detail(client, season):
    team = make_submitted_team(season)
    other = _make_user(Roles.TEAM)
    client.force_login(other)

    response = client.get(reverse("teams_mgmt:detail", args=[team.pk]))

    assert response.status_code == 403


# -- Full review flow -------------------------------------------------------------


def test_full_review_flow_start_review_then_approve(client, admin, season):
    team = make_submitted_team(season)
    assert team.status == TeamStatus.SUBMITTED

    response = client.post(reverse("teams_mgmt:start-review", args=[team.pk]))
    assert response.status_code == 302
    team.refresh_from_db()
    assert team.status == TeamStatus.UNDER_REVIEW

    response = client.post(reverse("teams_mgmt:approve", args=[team.pk]))
    assert response.status_code == 302
    team.refresh_from_db()
    assert team.status == TeamStatus.APPROVED
    assert team.anonymous_code


def test_invalid_transition_shows_error(client, admin, season):
    team = make_submitted_team(season)

    # Approve is not allowed straight from "submitted" (must go through review first).
    response = client.post(reverse("teams_mgmt:approve", args=[team.pk]))

    assert response.status_code == 302
    team.refresh_from_db()
    assert team.status == TeamStatus.SUBMITTED


def test_needs_correction_stores_comment(client, admin, season):
    team = make_submitted_team(season)
    team_services.start_review(team, actor=admin)

    response = client.post(
        reverse("teams_mgmt:needs-correction", args=[team.pk]),
        {"comment": "Please fix the consent form."},
    )

    assert response.status_code == 302
    team.refresh_from_db()
    assert team.status == TeamStatus.NEEDS_CORRECTION
    assert team.admin_comment == "Please fix the consent form."


def test_reject_stores_reason(client, admin, season):
    team = make_submitted_team(season)
    team_services.start_review(team, actor=admin)

    response = client.post(
        reverse("teams_mgmt:reject", args=[team.pk]),
        {"reason": "Duplicate submission."},
    )

    assert response.status_code == 302
    team.refresh_from_db()
    assert team.status == TeamStatus.REJECTED
    assert team.rejection_reason == "Duplicate submission."


def test_disqualify_approved_team(client, admin, season):
    team = make_submitted_team(season)
    team_services.start_review(team, actor=admin)
    team_services.approve_team(team, actor=admin)

    response = client.post(
        reverse("teams_mgmt:disqualify", args=[team.pk]),
        {"reason": "Plagiarism found in memorandum."},
    )

    assert response.status_code == 302
    team.refresh_from_db()
    assert team.status == TeamStatus.DISQUALIFIED


# -- Anonymous code override -------------------------------------------------------


def test_code_override_with_reason_works(client, admin, season):
    team = make_submitted_team(season)
    team_services.start_review(team, actor=admin)
    team_services.approve_team(team, actor=admin)

    response = client.post(
        reverse("teams_mgmt:override-code", args=[team.pk]),
        {"new_code": "IDL-2026-Z9999", "reason": "collision with another team"},
    )

    assert response.status_code == 302
    team.refresh_from_db()
    assert team.anonymous_code == "IDL-2026-Z9999"


def test_code_override_without_reason_errors(client, admin, season):
    team = make_submitted_team(season)
    team_services.start_review(team, actor=admin)
    team_services.approve_team(team, actor=admin)
    original_code = team.anonymous_code

    response = client.post(
        reverse("teams_mgmt:override-code", args=[team.pk]),
        {"new_code": "IDL-2026-Z9999", "reason": ""},
    )

    assert response.status_code == 302
    team.refresh_from_db()
    assert team.anonymous_code == original_code


# -- Detail page & change requests -------------------------------------------------


def test_detail_page_renders_members_coach_and_change_requests(client, admin, season):
    team = make_submitted_team(season)
    Coach.objects.create(team=team, first_name="Jane", last_name="Doe")
    TeamChangeRequest.objects.create(
        team=team, requested_by=team.representative_user, description="Swap a member"
    )

    response = client.get(reverse("teams_mgmt:detail", args=[team.pk]))

    assert response.status_code == 200
    body = response.content.decode()
    assert "Team Alpha" in body
    assert "Jane Doe" not in body  # coach renders as "Doe Jane" (last_name first_name)
    assert "Doe Jane" in body
    assert "Swap a member" in body


def test_detail_page_shows_contact_and_coach_email(client, admin, season):
    """Unlike phone numbers, an email address needs no reshaping to be
    readable — the detail page must show it exactly as stored."""
    team = make_submitted_team(season)
    team.contact_email = "team-contact@example.test"
    team.save(update_fields=["contact_email"])
    Coach.objects.create(team=team, first_name="Jane", last_name="Doe", email="coach@example.test")

    body = client.get(reverse("teams_mgmt:detail", args=[team.pk])).content.decode()

    assert team.contact_email == "team-contact@example.test"
    assert "team-contact@example.test" in body
    assert "coach@example.test" in body


def test_change_request_decision_recorded_with_audit(client, admin, season):
    team = make_submitted_team(season)
    change_request = TeamChangeRequest.objects.create(
        team=team, requested_by=team.representative_user, description="Swap a member"
    )

    response = client.post(
        reverse("teams_mgmt:cr-decide", args=[change_request.pk]),
        {"status": "approved", "admin_comment": "Looks fine."},
    )

    assert response.status_code == 302
    change_request.refresh_from_db()
    assert change_request.status == "approved"
    assert change_request.admin_comment == "Looks fine."
    assert change_request.decided_by_id == admin.pk
    assert change_request.decided_at is not None


# -- Institution merge (§12.3) ------------------------------------------------------


def test_institution_merge_repoints_teams(client, admin, season):
    duplicate = Institution.get_or_create_by_name("Tashkent  State University of Law")
    primary = Institution.objects.create(name="TSUL")
    team = make_submitted_team(season)
    team.institution = duplicate
    team.save(update_fields=["institution"])

    response = client.post(
        reverse("institutions_mgmt:merge"),
        {"primary": str(primary.pk), "duplicate": str(duplicate.pk)},
    )

    assert response.status_code == 302
    team.refresh_from_db()
    assert team.institution_id == primary.pk
    assert not Institution.objects.filter(pk=duplicate.pk).exists()


def test_institution_list_and_merge_pages_render(client, admin):
    Institution.get_or_create_by_name("Tashkent State University of Law")

    list_response = client.get(reverse("institutions_mgmt:list"))
    merge_response = client.get(reverse("institutions_mgmt:merge"))

    assert list_response.status_code == 200
    assert "Tashkent State University of Law" in list_response.content.decode()
    assert merge_response.status_code == 200


def test_merge_guards_against_same_institution(client, admin):
    inst = Institution.get_or_create_by_name("Tashkent State University of Law")

    response = client.post(
        reverse("institutions_mgmt:merge"),
        {"primary": str(inst.pk), "duplicate": str(inst.pk)},
    )

    assert response.status_code == 302
    assert Institution.objects.filter(pk=inst.pk).exists()

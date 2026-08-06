"""Tests for the team-facing registration UI (TZ FR-TEAM-001..009, §15.2).

`apps.teams.urls` is not yet wired into `config/urls.py` (out of this app's
ownership — see the note at the top of `apps.teams.urls`). To exercise the full
request/response cycle regardless of when that wiring lands, this module builds
its own URLConf (`config.urls` + `apps.teams.urls`) and activates it via
pytest-django's `urls` marker, pointing at this module itself.
"""

import pytest
from django.core import mail
from django.urls import include, path, reverse

from apps.accounts.models import Roles, User
from apps.competitions.models import SeasonStatus
from apps.competitions.services import create_season_with_defaults
from apps.institutions.models import Institution
from apps.teams.models import Coach, Team, TeamMember, TeamStatus
from config.urls import urlpatterns as _project_urlpatterns

urlpatterns = [*_project_urlpatterns, path("", include("apps.teams.urls"))]

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]

PASSWORD = "correct-horse-battery"


# -- Fixtures -------------------------------------------------------------------


@pytest.fixture
def season():
    return create_season_with_defaults(
        name="Season 2026",
        year=2026,
        slug="season-2026",
        is_current=True,
        status=SeasonStatus.REGISTRATION_OPEN,
    )


@pytest.fixture
def rep_user() -> User:
    return User.objects.create_user(email="rep@example.com", password=PASSWORD, role=Roles.TEAM)


@pytest.fixture
def verified_rep(client, rep_user):
    """A logged-in, email-verified team representative."""
    rep_user.mark_email_verified()
    client.force_login(rep_user)
    return rep_user


def make_member(team: Team, index: int = 0, **overrides) -> TeamMember:
    fields = {
        "team": team,
        "first_name": f"Name{index}",
        "last_name": f"Surname{index}",
        "email": f"student{index}@example.com",
        "study_level": "bachelor",
    }
    fields.update(overrides)
    return TeamMember.objects.create(**fields)


# -- Sign-up (FR-TEAM-001, FR-AUTH-002) -----------------------------------------


def test_signup_creates_team_user_and_sends_verification_email(client, season):
    response = client.post(
        reverse("teams:signup"),
        {
            "email": "newrep@example.com",
            "first_name": "Ada",
            "last_name": "Lovelace",
            "password1": "a-very-strong-passw0rd",
            "password2": "a-very-strong-passw0rd",
        },
    )

    assert response.status_code == 200
    assert "teams/signup_done.html" in [t.name for t in response.templates if t.name]

    user = User.objects.get(email="newrep@example.com")
    assert user.role == Roles.TEAM
    assert not user.email_verified
    assert user.check_password("a-very-strong-passw0rd")

    assert len(mail.outbox) == 1
    assert user.email in mail.outbox[0].to


def test_signup_shows_registration_closed_notice_without_current_season(client):
    response = client.get(reverse("teams:signup"))
    assert response.status_code == 200
    assert response.context["registration_closed_notice"] is True


# -- Access control ---------------------------------------------------------


def test_dashboard_requires_login(client):
    response = client.get(reverse("teams:dashboard"))
    assert response.status_code == 302
    assert reverse("accounts:login") in response.url


def test_unverified_rep_sees_verify_required_page(client, rep_user):
    client.force_login(rep_user)
    response = client.get(reverse("teams:dashboard"))
    assert response.status_code == 403
    assert "teams/verify_required.html" in [t.name for t in response.templates if t.name]


def test_judge_gets_403_on_team_dashboard(client, season):
    judge = User.objects.create_user(email="judge@example.com", password=PASSWORD, role=Roles.JUDGE)
    judge.mark_email_verified()
    client.force_login(judge)

    response = client.get(reverse("teams:dashboard"))
    assert response.status_code == 403


# -- Team creation ------------------------------------------------------------


def test_verified_rep_can_create_team(client, season, verified_rep):
    response = client.post(
        reverse("teams:apply"),
        {
            "name": "Team Alpha",
            "institution": "Tashkent State University of Law",
            "country": "Uzbekistan",
            "city": "Tashkent",
            "contact_email": "team-alpha@example.com",
            "phone": "+998901234567",
            "consent_confirmed": "on",
        },
    )

    assert response.status_code == 302
    assert response.url == reverse("teams:dashboard")

    team = Team.objects.get(representative_user=verified_rep, season=season)
    assert team.name == "Team Alpha"
    assert team.status == TeamStatus.DRAFT
    assert team.institution is not None
    assert team.institution.name == "Tashkent State University of Law"
    institutions = Institution.objects.filter(normalized_name="tashkent state university of law")
    assert institutions.count() == 1


# -- Members ------------------------------------------------------------------


def test_member_add_works(client, season, verified_rep):
    team = Team.objects.create(
        season=season,
        name="Team Alpha",
        representative_user=verified_rep,
        contact_email="team-alpha@example.com",
    )

    response = client.post(
        reverse("teams:member-add"),
        {
            "first_name": "John",
            "last_name": "Doe",
            "email": "john.doe@example.com",
            "study_level": "bachelor",
        },
    )

    assert response.status_code == 302
    assert response.url == reverse("teams:members")
    assert team.members.filter(is_active=True).count() == 1
    member = team.members.get()
    assert member.email == "john.doe@example.com"


def test_member_deactivate_soft_deletes(client, season, verified_rep):
    team = Team.objects.create(
        season=season,
        name="Team Alpha",
        representative_user=verified_rep,
        contact_email="team-alpha@example.com",
    )
    member = make_member(team, 0)

    response = client.post(reverse("teams:member-remove", args=[member.pk]))

    assert response.status_code == 302
    member.refresh_from_db()
    assert member.is_active is False


# -- Submit (FR-TEAM-002, FR-TEAM-007) -------------------------------------------


def test_submit_with_one_member_shows_validation_error(client, season, verified_rep):
    team = Team.objects.create(
        season=season,
        name="Team Alpha",
        representative_user=verified_rep,
        contact_email="team-alpha@example.com",
        consent_confirmed=True,
    )
    make_member(team, 0)

    response = client.post(reverse("teams:submit"), follow=True)

    assert response.status_code == 200
    messages = [str(m) for m in response.context["messages"]]
    assert any("at least 2" in message for message in messages)

    team.refresh_from_db()
    assert team.status == TeamStatus.DRAFT
    assert team.submitted_at is None


def test_submit_with_two_members_and_consent_succeeds(client, season, verified_rep):
    team = Team.objects.create(
        season=season,
        name="Team Alpha",
        representative_user=verified_rep,
        contact_email="team-alpha@example.com",
        consent_confirmed=True,
    )
    make_member(team, 0)
    make_member(team, 1)

    response = client.post(reverse("teams:submit"), follow=True)

    assert response.status_code == 200
    messages = [str(m) for m in response.context["messages"]]
    assert "Application submitted" in messages

    team.refresh_from_db()
    assert team.status == TeamStatus.SUBMITTED
    assert team.submitted_at is not None


# -- Coach --------------------------------------------------------------------


def test_coach_create_and_update(client, season, verified_rep):
    team = Team.objects.create(
        season=season,
        name="Team Alpha",
        representative_user=verified_rep,
        contact_email="team-alpha@example.com",
    )

    coach_data = {
        "first_name": "Coach",
        "last_name": "One",
        "position": "",
        "institution": "",
        "email": "",
        "phone": "",
    }
    response = client.post(reverse("teams:coach"), coach_data)
    assert response.status_code == 302
    assert Coach.objects.filter(team=team).count() == 1

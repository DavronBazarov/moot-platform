"""Tests for the team-facing appeals UI (TZ FR-APL-001,002,005, §15.2).

Uses the real `config.urls` (ROOT_URLCONF) — no `pytest.mark.urls` override.
`apps.appeals.urls` is not yet wired into `config/urls.py` (outside this app's
ownership — see the docstring in `apps.appeals.urls`). Until
`path("", include("apps.appeals.urls"))` lands there, `appeals:*` names won't
resolve and this suite fails with `NoReverseMatch`; that's expected until the
integration step runs. Mirrors `apps.memorandums.tests.test_team_ui`.
"""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.accounts.models import Roles, User
from apps.appeals.models import Appeal, AppealEvidence, AppealStatus
from apps.competitions.services import create_season_with_defaults
from apps.institutions.models import Institution
from apps.oral_rounds.models import OralRound, RoundStage
from apps.teams.models import Team, TeamStatus

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"
CODE_A = "IDL-2026-A0001"
CODE_B = "IDL-2026-B0002"


@pytest.fixture
def season():
    return create_season_with_defaults(name="S26", year=2026, slug="s26-appeals", is_current=True)


def _make_team(season, *, email: str, code: str, name: str, status=TeamStatus.APPROVED) -> Team:
    rep = User.objects.create_user(email=email, password=PASSWORD, role=Roles.TEAM)
    rep.mark_email_verified()
    institution = Institution.get_or_create_by_name(f"University of {name}")
    return Team.objects.create(
        season=season,
        name=name,
        representative_user=rep,
        contact_email=email,
        institution=institution,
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


def make_round(season, claimant, respondent, order=1):
    stage = RoundStage.objects.create(season=season, name=f"Stage {order}", order=order)
    return OralRound.objects.create(
        stage=stage, round_number=1, claimant_team=claimant, respondent_team=respondent
    )


# -- Create form: mandatory warning -------------------------------------------


def test_create_view_shows_mandatory_warning(client, logged_in):
    response = client.get(reverse("appeals:create"))
    assert response.status_code == 200
    content = response.content.decode()
    assert "Appeals against a judge's legal position or score are not accepted." in content


# -- Create: happy path with evidence ------------------------------------------


def test_create_appeal_with_evidence(client, season, logged_in):
    opponent = _make_team(season, email="rep-b@example.com", code=CODE_B, name="Falcons")
    oral_round = make_round(season, logged_in, opponent)

    response = client.post(
        reverse("appeals:create"),
        {
            "description": "The opposing team's memorandum revealed their institution name.",
            "requested_action": "Please investigate.",
            "related_round": str(oral_round.pk),
            "evidence": [
                SimpleUploadedFile("proof1.pdf", b"%PDF-1.4 evidence one"),
                SimpleUploadedFile("proof2.pdf", b"%PDF-1.4 evidence two"),
            ],
        },
        follow=True,
    )

    assert response.status_code == 200
    assert response.redirect_chain[-1][0] == reverse("appeals:list")

    appeal = Appeal.objects.get(team=logged_in)
    assert appeal.status == AppealStatus.SUBMITTED
    assert appeal.related_round_id == oral_round.pk
    assert appeal.requested_action == "Please investigate."
    assert AppealEvidence.objects.filter(appeal=appeal).count() == 2

    content = response.content.decode()
    assert "revealed their institution name" in content
    assert "Submitted" in content


def test_create_appeal_requires_description(client, season, logged_in):
    response = client.post(reverse("appeals:create"), {"description": "", "requested_action": ""})
    assert response.status_code == 200
    assert not Appeal.objects.filter(team=logged_in).exists()
    assert "form" in response.context
    assert response.context["form"].errors


def test_related_round_choices_limited_to_own_team(client, season, logged_in):
    opponent = _make_team(season, email="rep-b2@example.com", code=CODE_B, name="Falcons2")
    other_a = _make_team(season, email="rep-c@example.com", code="IDL-2026-C0003", name="Hawks")
    other_b = _make_team(season, email="rep-d@example.com", code="IDL-2026-D0004", name="Owls")
    my_round = make_round(season, logged_in, opponent, order=1)
    other_round = make_round(season, other_a, other_b, order=2)

    response = client.get(reverse("appeals:create"))
    form = response.context["form"]
    round_ids = {choice.pk for choice in form.fields["related_round"].queryset}
    assert round_ids == {my_round.pk}
    assert other_round.pk not in round_ids


# -- List: own team's appeals only --------------------------------------------


def test_list_shows_own_appeals_with_status_and_decision(client, season, logged_in):
    appeal = Appeal.objects.create(
        season=season,
        team=logged_in,
        description="A" * 300,  # long enough to be excerpted
        status=AppealStatus.SATISFIED,
        decision="Confirmed and penalty applied.",
    )
    response = client.get(reverse("appeals:list"))
    assert response.status_code == 200
    content = response.content.decode()
    assert "Confirmed and penalty applied." in content
    assert appeal.get_status_display() in content


def test_list_never_shows_other_teams_appeals(client, season, logged_in):
    other = _make_team(season, email="rep-e@example.com", code="IDL-2026-E0005", name="Wolves")
    Appeal.objects.create(season=season, team=other, description="Other team's secret appeal.")

    response = client.get(reverse("appeals:list"))
    assert response.status_code == 200
    assert "Other team's secret appeal." not in response.content.decode()


# -- Access control -------------------------------------------------------------


def test_appeals_require_login(client):
    response = client.get(reverse("appeals:list"))
    assert response.status_code == 302
    assert reverse("accounts:login") in response.url


def test_non_approved_team_is_blocked(client, season):
    team = _make_team(
        season,
        email="rep-draft@example.com",
        code="IDL-2026-F0006",
        name="Draft Team",
        status=TeamStatus.SUBMITTED,
    )
    client.force_login(team.representative_user)

    list_response = client.get(reverse("appeals:list"))
    create_response = client.get(reverse("appeals:create"))

    assert list_response.status_code == 403
    assert create_response.status_code == 403
    assert not Appeal.objects.filter(team=team).exists()

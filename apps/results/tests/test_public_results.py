"""Tests for the public results page and the team-facing results cabinet
(TZ FR-RES-006,007, §15.1, §15.2).

Uses the real `config.urls` (ROOT_URLCONF) — no `pytest.mark.urls` override.
`apps.results.urls` is not yet wired into `config/urls.py` (outside this app's
ownership — see the docstring in `apps.results.urls`). Until
`path("", include("apps.results.urls"))` lands there, `results:*` names won't
resolve and this suite fails with `NoReverseMatch`; that's expected until the
integration step runs. Mirrors `apps.memorandums.tests.test_team_ui` /
`apps.oral_rounds.tests.test_participant_ui`.

SECURITY (§10.15, FR-RES-006): the sharpest tests here assert that a
non-published `TeamSeasonResult` — and a non-published `Award` — never reach
the public page, and that another team's name never leaks through it either.
"""

from decimal import Decimal

import pytest
from django.urls import reverse

from apps.accounts.models import Roles, User
from apps.certificates import services as certificate_services
from apps.certificates.models import CertificateType
from apps.common.tests.helpers import ADMIN_PREFIX, REP_PREFIX, next_phone
from apps.competitions.services import create_season_with_defaults
from apps.institutions.models import Institution
from apps.results.models import Award, AwardType, ResultStatus, TeamSeasonResult
from apps.teams.models import Team, TeamStatus

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"


@pytest.fixture
def season():
    return create_season_with_defaults(name="S26", year=2026, slug="s26-results", is_current=True)


@pytest.fixture
def admin():
    return User.objects.create_user(
        phone=next_phone(ADMIN_PREFIX), password=PASSWORD, role=Roles.ADMIN
    )


def make_team(season, idx: int, name: str, status=TeamStatus.APPROVED) -> Team:
    rep = User.objects.create_user(phone=next_phone(REP_PREFIX), password=PASSWORD, role=Roles.TEAM)
    institution = Institution.get_or_create_by_name(f"University of {name}")
    return Team.objects.create(
        season=season,
        name=name,
        representative_user=rep,
        institution=institution,
        status=status,
        anonymous_code=f"IDL-2026-A{idx:04d}",
    )


def make_result(season, team, status, rank=None, final=Decimal("90.00")) -> TeamSeasonResult:
    return TeamSeasonResult.objects.create(
        season=season,
        team=team,
        status=status,
        rank=rank,
        final_score=final,
        written_percent=Decimal("88.00"),
        oral_percent=Decimal("92.00"),
        wins=3,
    )


# -- Public results page: only published rows ----------------------------------


def test_public_results_shows_only_published_rows(client, season):
    published_team = make_team(season, 1, "Eagles")
    calculated_team = make_team(season, 2, "Falcons")
    approved_team = make_team(season, 3, "Hawks")
    make_result(season, published_team, ResultStatus.PUBLISHED, rank=1)
    make_result(season, calculated_team, ResultStatus.CALCULATED, rank=2)
    make_result(season, approved_team, ResultStatus.APPROVED, rank=3)

    response = client.get(reverse("results:public"))

    assert response.status_code == 200
    result_teams = {result.team_id for result in response.context["results"]}
    assert result_teams == {published_team.pk}

    content = response.content.decode()
    assert "Eagles" in content
    assert "Falcons" not in content
    assert "Hawks" not in content


def test_public_results_empty_shows_not_published_message(client, season):
    response = client.get(reverse("results:public"))
    assert response.status_code == 200
    assert "Results have not been published yet." in response.content.decode()


def test_public_awards_shows_only_published_awards(client, season):
    winner = make_team(season, 1, "Eagles")
    Award.objects.create(
        season=season,
        type=AwardType.CHAMPION,
        title_uz="Competition Champion",
        team=winner,
        is_published=True,
    )
    Award.objects.create(
        season=season,
        type=AwardType.BEST_MEMORANDUM,
        title_uz="Best Memorandum (draft)",
        team=winner,
        is_published=False,
    )
    make_result(season, winner, ResultStatus.PUBLISHED, rank=1)

    response = client.get(reverse("results:public"))
    content = response.content.decode()
    assert "Competition Champion" in content
    assert "Best Memorandum (draft)" not in content


# -- Team results view: own row, gated details ----------------------------------


def test_team_results_requires_login(client):
    response = client.get(reverse("results:team-results"))
    assert response.status_code == 302
    assert reverse("accounts:login") in response.url


def test_team_results_hides_details_before_approval(client, season):
    team = make_team(season, 1, "Eagles")
    make_result(season, team, ResultStatus.CALCULATED, rank=1)
    client.force_login(team.representative_user)

    response = client.get(reverse("results:team-results"))

    assert response.status_code == 200
    assert response.context["show_details"] is False
    assert "not available yet" in response.content.decode().lower()


def test_team_results_approved_shows_pending_note_and_scores_but_hides_rank(client, season):
    team = make_team(season, 1, "Eagles")
    make_result(season, team, ResultStatus.APPROVED, rank=1, final=Decimal("87.00"))
    client.force_login(team.representative_user)

    response = client.get(reverse("results:team-results"))

    assert response.status_code == 200
    assert response.context["show_details"] is True
    assert response.context["pending_publication"] is True
    content = response.content.decode()
    assert "pending publication" in content.lower()
    assert "87.00" in content  # final score is visible
    assert "Rank" not in content  # rank is withheld until published


def test_team_results_published_shows_rank(client, season):
    team = make_team(season, 1, "Eagles")
    make_result(season, team, ResultStatus.PUBLISHED, rank=1, final=Decimal("87.00"))
    client.force_login(team.representative_user)

    response = client.get(reverse("results:team-results"))

    assert response.status_code == 200
    assert response.context["pending_publication"] is False
    content = response.content.decode()
    assert "Rank" in content
    assert ">1<" in content or ">1</dd>" in content


def test_team_results_never_shows_other_teams_row(client, season):
    my_team = make_team(season, 1, "Eagles")
    other_team = make_team(season, 2, "Falcons")
    make_result(season, my_team, ResultStatus.PUBLISHED, rank=1)
    make_result(season, other_team, ResultStatus.PUBLISHED, rank=2)
    client.force_login(my_team.representative_user)

    response = client.get(reverse("results:team-results"))

    assert response.context["result"].team_id == my_team.pk


# -- Certificates section --------------------------------------------------------


def test_team_results_lists_matching_certificates_excludes_revoked_and_others(
    client, season, admin
):
    team = make_team(season, 1, "Eagles")
    other_team = make_team(season, 2, "Falcons")

    mine = certificate_services.generate_certificate(
        season=season,
        recipient_type=CertificateType.PARTICIPANT,
        recipient_name="Eagles Representative",
        team_or_institution=team.anonymous_code,
        actor=admin,
    )
    revoked = certificate_services.generate_certificate(
        season=season,
        recipient_type=CertificateType.PARTICIPANT,
        recipient_name="Eagles Old Certificate",
        team_or_institution=team.anonymous_code,
        actor=admin,
    )
    certificate_services.revoke_certificate(revoked, admin, reason="issued in error")
    others = certificate_services.generate_certificate(
        season=season,
        recipient_type=CertificateType.PARTICIPANT,
        recipient_name="Falcons Representative",
        team_or_institution=other_team.anonymous_code,
        actor=admin,
    )

    client.force_login(team.representative_user)
    response = client.get(reverse("results:team-results"))

    assert response.status_code == 200
    shown_serials = {cert.serial_number for cert in response.context["certificates"]}
    assert shown_serials == {mine.serial_number}
    content = response.content.decode()
    assert reverse("certificates:download", args=[mine.verification_code]) in content
    assert revoked.serial_number not in content
    assert others.serial_number not in content

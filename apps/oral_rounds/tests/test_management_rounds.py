"""Admin oral-rounds management UI tests (TZ FR-RND-001..006, FR-OEV-003,004).

Uses the real `config.urls` (ROOT_URLCONF) — no `pytest.mark.urls` override.
`apps.oral_rounds.management_urls` is not yet wired into `config/urls.py`
(integration step, out of this task's file ownership — see the docstring in
`apps/oral_rounds/management_urls.py`). Until
`path("", include("apps.oral_rounds.management_urls"))` is added there, the
`rounds_mgmt:*` names won't resolve and these tests will fail with
`NoReverseMatch`; that is expected until the integration step runs.
"""

from __future__ import annotations

import pytest
from django.urls import reverse

from apps.accounts.models import Roles, User
from apps.common.tests.helpers import ADMIN_PREFIX, JUDGE_PREFIX, REP_PREFIX, next_phone
from apps.competitions.services import create_season_with_defaults
from apps.judges.models import JudgeProfile, JudgeStatus
from apps.oral_rounds import services
from apps.oral_rounds.models import (
    OralRound,
    PairingMethod,
    RoundJudge,
    RoundStage,
    RoundStatus,
    StageType,
    Venue,
)
from apps.teams.models import Team, TeamStatus

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"  # noqa: S105 — test fixture, not a real secret

ORAL_SCORES = {
    "legal_knowledge_score": "13",
    "answers_score": "12.5",
    "advocacy_score": "14",
    "rebuttal_score": "11",
    "etiquette_score": "15",
}
LOW_ORAL_SCORES = dict.fromkeys(ORAL_SCORES, "10")


@pytest.fixture
def season():
    return create_season_with_defaults(name="S26-Rounds", year=2026, slug="s26-rounds")


@pytest.fixture
def admin(client) -> User:
    user = User.objects.create_user(
        phone=next_phone(ADMIN_PREFIX), password=PASSWORD, role=Roles.ADMIN
    )
    client.force_login(user)
    return user


def make_team(season, idx: int) -> Team:
    rep = User.objects.create_user(phone=next_phone(REP_PREFIX), password=PASSWORD, role=Roles.TEAM)
    return Team.objects.create(
        season=season,
        name=f"Team {idx}",
        representative_user=rep,
        status=TeamStatus.APPROVED,
        anonymous_code=f"IDL-2026-A{idx:04d}",
    )


def make_judge(idx: int, max_oral: int = 4) -> JudgeProfile:
    user = User.objects.create_user(
        phone=next_phone(JUDGE_PREFIX), password=PASSWORD, role=Roles.JUDGE
    )
    return JudgeProfile.objects.create(
        user=user, status=JudgeStatus.APPROVED, max_oral_rounds=max_oral
    )


def make_stage(season, **kwargs) -> RoundStage:
    defaults = {"name": "Qualifying", "order": 1, "type": StageType.QUALIFYING, "judge_count": 3}
    defaults.update(kwargs)
    return RoundStage.objects.create(season=season, **defaults)


# -- Access control ----------------------------------------------------------------


def test_admin_sees_stages_page(client, admin, season):
    response = client.get(reverse("rounds_mgmt:stages"), {"season": str(season.pk)})
    assert response.status_code == 200


def test_team_role_forbidden(client, season):
    team_user = User.objects.create_user(
        phone=next_phone(REP_PREFIX), password=PASSWORD, role=Roles.TEAM
    )
    client.force_login(team_user)

    response = client.get(reverse("rounds_mgmt:stages"))

    assert response.status_code == 403


# -- Stage create (FR-RND-001, FR-RND-006) ------------------------------------------


def test_stage_create(client, admin, season):
    response = client.post(
        reverse("rounds_mgmt:stage-add"),
        {
            "season": str(season.pk),
            "name": "Quarterfinal",
            "order": 2,
            "type": StageType.QUARTERFINAL,
            "pairing_method": PairingMethod.SEED,
            "judge_count": 3,
        },
        follow=True,
    )

    assert response.status_code == 200
    stage = RoundStage.objects.get(season=season, name="Quarterfinal")
    assert stage.pairing_method == PairingMethod.SEED


def test_stage_create_rejects_even_judge_count(client, admin, season):
    response = client.post(
        reverse("rounds_mgmt:stage-add"),
        {
            "season": str(season.pk),
            "name": "Bad stage",
            "order": 3,
            "type": StageType.OTHER,
            "pairing_method": PairingMethod.RANDOM,
            "judge_count": 4,
        },
        follow=True,
    )

    assert response.status_code == 200
    assert not RoundStage.objects.filter(name="Bad stage").exists()
    page_messages = " ".join(str(m) for m in response.context["messages"])
    assert "odd" in page_messages.lower()


# -- Generate pairings (random, FR-RND-002) -----------------------------------------


def test_generate_random_pairings_creates_rounds(client, admin, season):
    stage = make_stage(season, pairing_method=PairingMethod.RANDOM)
    for i in range(4):
        make_team(season, i + 1)

    response = client.post(
        reverse("rounds_mgmt:stage-generate-random", args=[stage.pk]), follow=True
    )

    assert response.status_code == 200
    assert OralRound.objects.filter(stage=stage).count() == 2
    page_messages = " ".join(str(m) for m in response.context["messages"])
    assert "Generated 2 round" in page_messages


# -- Assign judges (FR-RND-006) -----------------------------------------------------


def test_assign_judges(client, admin, season):
    stage = make_stage(season)
    make_team(season, 1)
    make_team(season, 2)
    services.generate_qualifying_pairings(stage, actor=admin)
    oral_round = stage.rounds.first()
    for i in range(3):
        make_judge(i + 1)

    response = client.post(
        reverse("rounds_mgmt:round-assign-judges", args=[oral_round.pk]), follow=True
    )

    assert response.status_code == 200
    assert RoundJudge.objects.filter(oral_round=oral_round).count() == 3


# -- Operator link (section 6.6) ----------------------------------------------------


def test_operator_link_shown_once(client, admin, season):
    stage = make_stage(season)
    make_team(season, 1)
    make_team(season, 2)
    services.generate_qualifying_pairings(stage, actor=admin)
    oral_round = stage.rounds.first()

    response = client.post(
        reverse("rounds_mgmt:round-operator-link", args=[oral_round.pk]), follow=True
    )

    assert response.status_code == 200
    page_messages = " ".join(str(m) for m in response.context["messages"])
    assert f"/timer/{oral_round.pk}/" in page_messages
    oral_round.refresh_from_db()
    assert oral_round.operator_token_hash != ""


# -- Finalize (FR-OEV-003,004) -------------------------------------------------------


def test_finalize_round_sets_winner(client, admin, season):
    stage = make_stage(season)
    make_team(season, 1)
    make_team(season, 2)
    services.generate_qualifying_pairings(stage, actor=admin)
    oral_round = stage.rounds.first()
    for i in range(3):
        make_judge(i + 1)
    services.assign_round_judges(oral_round, actor=admin)
    for round_judge in oral_round.judges.select_related("judge"):
        services.submit_oral_evaluation(
            oral_round,
            round_judge.judge,
            oral_round.claimant_team,
            ORAL_SCORES,
            "",
            actor=round_judge.judge.user,
        )
        services.submit_oral_evaluation(
            oral_round,
            round_judge.judge,
            oral_round.respondent_team,
            LOW_ORAL_SCORES,
            "",
            actor=round_judge.judge.user,
        )

    response = client.post(reverse("rounds_mgmt:round-finalize", args=[oral_round.pk]), follow=True)

    assert response.status_code == 200
    oral_round.refresh_from_db()
    assert oral_round.status == RoundStatus.FINALIZED
    assert oral_round.winner_team_id == oral_round.claimant_team_id


# -- Venue CRUD smoke ----------------------------------------------------------------


def test_venue_crud(client, admin, season):
    add_response = client.post(
        reverse("rounds_mgmt:venue-add"),
        {
            "season": str(season.pk),
            "name": "Main Hall",
            "room": "101",
            "type": Venue.VenueType.OFFLINE,
            "meeting_url": "",
            "notes": "",
        },
        follow=True,
    )
    assert add_response.status_code == 200
    venue = Venue.objects.get(season=season, name="Main Hall")

    list_response = client.get(reverse("rounds_mgmt:venues"), {"season": str(season.pk)})
    assert list_response.status_code == 200
    assert "Main Hall" in list_response.content.decode()

    edit_response = client.post(
        reverse("rounds_mgmt:venue-edit", args=[venue.pk]),
        {
            "name": "Main Hall B",
            "room": "102",
            "type": Venue.VenueType.HYBRID,
            "meeting_url": "https://example.com/room",
            "notes": "updated",
        },
        follow=True,
    )
    assert edit_response.status_code == 200
    venue.refresh_from_db()
    assert venue.name == "Main Hall B"
    assert venue.type == Venue.VenueType.HYBRID

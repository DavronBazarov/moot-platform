"""Tests for the participant-facing oral rounds UI (TZ §6.6, FR-TIM-001..004,
FR-OEV-001..002, §15.2, §15.3).

Uses the real `config.urls` (ROOT_URLCONF) — no `pytest.mark.urls` override.
`apps.oral_rounds.urls` is not yet wired into `config/urls.py` (that file is
outside this app's ownership — see the docstring in `apps.oral_rounds.urls`).
Until `path("", include("apps.oral_rounds.urls"))` is added there, the
`oral_rounds:*` names won't resolve and these tests will fail with
`NoReverseMatch`; that's expected until the integration step runs. Mirrors
`apps.written_evaluations.tests.test_judge_eval_ui`.
"""

import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.common.tests.helpers import (
    ADMIN_PREFIX,
    JUDGE_PREFIX,
    REP_PREFIX,
    member_phone,
    next_phone,
)
from apps.competitions.services import create_season_with_defaults
from apps.institutions.models import Institution
from apps.judges.models import JudgeProfile, JudgeStatus
from apps.oral_rounds import services
from apps.oral_rounds.models import (
    OralEvaluation,
    OralRound,
    RoundJudge,
    RoundStage,
    StageType,
    TimerSegment,
)
from apps.teams.models import Team, TeamMember, TeamStatus

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"

ORAL_SCORES = {
    "legal_knowledge_score": "13",
    "answers_score": "12.5",
    "advocacy_score": "14",
    "rebuttal_score": "11",
    "etiquette_score": "15",
}  # jami 65.5


# -- Fixtures / small helpers (mirrors apps.oral_rounds.tests.test_services) ---


@pytest.fixture
def season():
    return create_season_with_defaults(name="S26", year=2026, slug="s26-oral-ui", is_current=True)


@pytest.fixture
def admin():
    return User.objects.create_user(
        phone=next_phone(ADMIN_PREFIX), password=PASSWORD, role=Roles.ADMIN
    )


def make_team(season, idx, institution=None, name=None):
    rep = User.objects.create_user(phone=next_phone(REP_PREFIX), password=PASSWORD, role=Roles.TEAM)
    return Team.objects.create(
        season=season,
        name=name or f"Team {idx}",
        representative_user=rep,
        status=TeamStatus.APPROVED,
        anonymous_code=f"IDL-2026-A{idx:04d}",
        institution=institution,
    )


def make_member(team, idx=1, first="Aziz", last="Karimov"):
    return TeamMember.objects.create(
        team=team, first_name=first, last_name=last, phone=member_phone()
    )


def make_judge(idx, max_oral=4):
    user = User.objects.create_user(
        phone=next_phone(JUDGE_PREFIX), password=PASSWORD, role=Roles.JUDGE
    )
    return JudgeProfile.objects.create(
        user=user, status=JudgeStatus.APPROVED, max_oral_rounds=max_oral
    )


def make_stage(season, order=1, stage_type=StageType.QUALIFYING):
    return RoundStage.objects.create(
        season=season, name=f"Stage {order}", order=order, type=stage_type
    )


def make_round(season, claimant=None, respondent=None, order=None):
    order = order or (RoundStage.objects.filter(season=season).count() + 1)
    stage = make_stage(season, order=order)
    claimant = claimant or make_team(season, 1)
    respondent = respondent or make_team(season, 2)
    return OralRound.objects.create(
        stage=stage, round_number=1, claimant_team=claimant, respondent_team=respondent
    )


def add_judge_to_round(oral_round, judge, is_presiding=False):
    return RoundJudge.objects.create(oral_round=oral_round, judge=judge, is_presiding=is_presiding)


# -- Timer operator (§6.6, FR-TIM-001..004) --------------------------------------


def test_operator_valid_token_200(client, season, admin):
    oral_round = make_round(season)
    services.create_timers(oral_round)
    raw = services.issue_operator_token(oral_round, actor=admin, hours=1)

    response = client.get(reverse("oral_rounds:operator", args=[oral_round.pk, raw]))
    assert response.status_code == 200
    content = response.content.decode()
    assert oral_round.claimant_team.anonymous_code in content
    assert oral_round.respondent_team.anonymous_code in content
    assert "15:00" in content  # allocated claimant-main, formatted mm:ss


def test_operator_wrong_token_403(client, season, admin):
    oral_round = make_round(season)
    services.create_timers(oral_round)
    services.issue_operator_token(oral_round, actor=admin, hours=1)

    response = client.get(reverse("oral_rounds:operator", args=[oral_round.pk, "wrong-token"]))
    assert response.status_code == 403


def test_operator_expired_token_403(client, season, admin):
    oral_round = make_round(season)
    services.create_timers(oral_round)
    raw = services.issue_operator_token(oral_round, actor=admin, hours=1)
    oral_round.operator_token_expires_at = timezone.now() - timedelta(minutes=1)
    oral_round.save(update_fields=["operator_token_expires_at"])

    response = client.get(reverse("oral_rounds:operator", args=[oral_round.pk, raw]))
    assert response.status_code == 403


def test_operator_page_never_leaks_team_identity(client, season, admin):
    secret_institution = Institution.get_or_create_by_name("Operator Secret University")
    secret_name = "The Secret Advocates"
    claimant = make_team(season, 1, institution=secret_institution, name=secret_name)
    respondent = make_team(season, 2)
    oral_round = make_round(season, claimant=claimant, respondent=respondent)
    services.create_timers(oral_round)
    raw = services.issue_operator_token(oral_round, actor=admin, hours=1)

    response = client.get(reverse("oral_rounds:operator", args=[oral_round.pk, raw]))
    assert response.status_code == 200
    content = response.content.decode()
    assert secret_name not in content
    assert secret_institution.name not in content
    assert claimant.anonymous_code in content


def test_operator_action_start_returns_running_state(client, season, admin):
    oral_round = make_round(season)
    services.create_timers(oral_round)
    raw = services.issue_operator_token(oral_round, actor=admin, hours=1)
    action_url = reverse("oral_rounds:operator-action", args=[oral_round.pk, raw])

    response = client.post(
        action_url,
        data=json.dumps({"segment": TimerSegment.CLAIMANT_MAIN, "action": "start"}),
        content_type="application/json",
    )
    assert response.status_code == 200
    data = response.json()
    segment = next(s for s in data["segments"] if s["segment"] == TimerSegment.CLAIMANT_MAIN)
    assert segment["status"] == "running"

    state_url = reverse("oral_rounds:operator-state", args=[oral_round.pk, raw])
    state_response = client.get(state_url)
    assert state_response.status_code == 200
    state_data = state_response.json()
    segment2 = next(s for s in state_data["segments"] if s["segment"] == TimerSegment.CLAIMANT_MAIN)
    assert segment2["status"] == "running"


def test_operator_action_wrong_token_403(client, season, admin):
    oral_round = make_round(season)
    services.create_timers(oral_round)
    services.issue_operator_token(oral_round, actor=admin, hours=1)

    response = client.post(
        reverse("oral_rounds:operator-action", args=[oral_round.pk, "wrong-token"]),
        data=json.dumps({"segment": TimerSegment.CLAIMANT_MAIN, "action": "start"}),
        content_type="application/json",
    )
    assert response.status_code == 403


def test_operator_action_invalid_transition_returns_400(client, season, admin):
    oral_round = make_round(season)
    services.create_timers(oral_round)
    raw = services.issue_operator_token(oral_round, actor=admin, hours=1)
    action_url = reverse("oral_rounds:operator-action", args=[oral_round.pk, raw])

    # Pause before start is an invalid transition (services.timer_action).
    response = client.post(
        action_url,
        data=json.dumps({"segment": TimerSegment.CLAIMANT_MAIN, "action": "pause"}),
        content_type="application/json",
    )
    assert response.status_code == 400
    assert "error" in response.json()


# -- Judge oral evaluation --------------------------------------------------------


def test_judge_rounds_requires_login(client):
    response = client.get(reverse("oral_rounds:judge-rounds"))
    assert response.status_code == 302
    assert reverse("accounts:login") in response.url


def test_judge_rounds_requires_judge_role(client, season):
    team_user = User.objects.create_user(
        phone=next_phone(REP_PREFIX), password=PASSWORD, role=Roles.TEAM
    )
    client.force_login(team_user)

    response = client.get(reverse("oral_rounds:judge-rounds"))
    assert response.status_code == 403


def test_judge_rounds_shows_only_own_panel_rounds(client, season, admin):
    mine = make_judge(1)
    other = make_judge(2)
    my_round = make_round(season, claimant=make_team(season, 1), respondent=make_team(season, 2))
    add_judge_to_round(my_round, mine)
    other_round = make_round(season, claimant=make_team(season, 3), respondent=make_team(season, 4))
    add_judge_to_round(other_round, other)

    client.force_login(mine.user)
    response = client.get(reverse("oral_rounds:judge-rounds"))
    assert response.status_code == 200
    content = response.content.decode()
    assert my_round.claimant_team.anonymous_code in content
    assert other_round.claimant_team.anonymous_code not in content


def test_evaluate_judge_not_on_panel_returns_404(client, season, admin):
    outsider = make_judge(99)
    claimant = make_team(season, 1)
    respondent = make_team(season, 2)
    oral_round = make_round(season, claimant=claimant, respondent=respondent)

    client.force_login(outsider.user)
    response = client.get(reverse("oral_rounds:judge-evaluate", args=[oral_round.pk, claimant.pk]))
    assert response.status_code == 404


def test_evaluate_team_not_in_round_returns_404(client, season, admin):
    judge = make_judge(1)
    claimant = make_team(season, 1)
    respondent = make_team(season, 2)
    oral_round = make_round(season, claimant=claimant, respondent=respondent)
    add_judge_to_round(oral_round, judge)
    other_team = make_team(season, 3)

    client.force_login(judge.user)
    response = client.get(
        reverse("oral_rounds:judge-evaluate", args=[oral_round.pk, other_team.pk])
    )
    assert response.status_code == 404


def _formset_post_data(member, score="14", eligible=True, notes="clear delivery"):
    data = {
        "form-TOTAL_FORMS": "1",
        "form-INITIAL_FORMS": "0",
        "form-MIN_NUM_FORMS": "0",
        "form-MAX_NUM_FORMS": "1000",
        "form-0-team_member": str(member.pk),
        "form-0-score": score,
        "form-0-notes": notes,
    }
    if eligible:
        data["form-0-eligible"] = "on"
    return data


def test_evaluate_post_submits_and_locks(client, season, admin):
    judge = make_judge(1)
    claimant = make_team(season, 1)
    respondent = make_team(season, 2)
    oral_round = make_round(season, claimant=claimant, respondent=respondent)
    add_judge_to_round(oral_round, judge)
    member = make_member(claimant, 1)

    client.force_login(judge.user)
    url = reverse("oral_rounds:judge-evaluate", args=[oral_round.pk, claimant.pk])

    post_data = {**ORAL_SCORES, "comments": "well argued", **_formset_post_data(member)}
    response = client.post(url, post_data, follow=True)
    assert response.status_code == 200

    evaluation = OralEvaluation.objects.get(oral_round=oral_round, judge=judge, team=claimant)
    assert evaluation.submitted_at is not None
    assert evaluation.total_score == Decimal("65.5")
    assert evaluation.speakers.get(team_member=member).score == Decimal("14")
    assert evaluation.speakers.get(team_member=member).eligible_for_best_speaker is True

    # Subsequent GET is read-only.
    get_response = client.get(url)
    assert get_response.status_code == 200
    assert "evaluation" in get_response.context
    assert "form" not in get_response.context
    assert "65.5" in get_response.content.decode()

    # Subsequent POST is rejected — a submitted evaluation cannot be changed.
    tampered = dict(post_data, legal_knowledge_score="1")
    post_response = client.post(url, tampered)
    assert post_response.status_code == 200
    evaluation.refresh_from_db()
    assert evaluation.legal_knowledge_score == Decimal("13")


def test_evaluate_missing_score_rejected(client, season, admin):
    judge = make_judge(1)
    claimant = make_team(season, 1)
    respondent = make_team(season, 2)
    oral_round = make_round(season, claimant=claimant, respondent=respondent)
    add_judge_to_round(oral_round, judge)

    client.force_login(judge.user)
    url = reverse("oral_rounds:judge-evaluate", args=[oral_round.pk, claimant.pk])

    incomplete = dict(ORAL_SCORES)
    del incomplete["etiquette_score"]
    response = client.post(
        url,
        {
            **incomplete,
            "comments": "",
            "form-TOTAL_FORMS": "0",
            "form-INITIAL_FORMS": "0",
            "form-MIN_NUM_FORMS": "0",
            "form-MAX_NUM_FORMS": "1000",
        },
    )
    assert response.status_code == 200
    assert not OralEvaluation.objects.filter(oral_round=oral_round, judge=judge).exists()


def test_team_identity_never_leaks_to_judge_pages(client, season, admin):
    secret_institution = Institution.get_or_create_by_name("Definitely Secret Law University")
    secret_name = "The Confidential Falcons"
    judge = make_judge(1)
    claimant = make_team(season, 1, institution=secret_institution, name=secret_name)
    respondent = make_team(season, 2)
    oral_round = make_round(season, claimant=claimant, respondent=respondent)
    add_judge_to_round(oral_round, judge)
    make_member(claimant, 1)

    client.force_login(judge.user)
    list_response = client.get(reverse("oral_rounds:judge-rounds"))
    detail_response = client.get(
        reverse("oral_rounds:judge-evaluate", args=[oral_round.pk, claimant.pk])
    )

    for response in (list_response, detail_response):
        assert response.status_code == 200
        content = response.content.decode()
        assert secret_name not in content
        assert secret_institution.name not in content

    detail_content = detail_response.content.decode()
    assert claimant.anonymous_code in detail_content


# -- Team schedule ----------------------------------------------------------------


def test_team_schedule_requires_login(client):
    response = client.get(reverse("oral_rounds:team-schedule"))
    assert response.status_code == 302


def test_team_schedule_shows_own_round_and_opponent_code_only(client, season, admin):
    secret_institution = Institution.get_or_create_by_name("Opponent University")
    opponent_name = "The Opposing Wolves"
    my_team = make_team(season, 1)
    opponent = make_team(season, 2, institution=secret_institution, name=opponent_name)
    oral_round = make_round(season, claimant=my_team, respondent=opponent)

    client.force_login(my_team.representative_user)
    response = client.get(reverse("oral_rounds:team-schedule"))
    assert response.status_code == 200
    content = response.content.decode()
    assert oral_round.stage.name in content
    assert opponent.anonymous_code in content
    assert opponent_name not in content
    assert secret_institution.name not in content


def test_team_schedule_shows_result_when_finalized(client, season, admin):
    my_team = make_team(season, 1)
    opponent = make_team(season, 2)
    oral_round = make_round(season, claimant=my_team, respondent=opponent)
    judge = make_judge(1)
    add_judge_to_round(oral_round, judge)
    services.submit_oral_evaluation(oral_round, judge, my_team, ORAL_SCORES, "", actor=judge.user)
    low = dict.fromkeys(ORAL_SCORES, "10")
    services.submit_oral_evaluation(oral_round, judge, opponent, low, "", actor=judge.user)
    services.finalize_round(oral_round, actor=admin)

    client.force_login(my_team.representative_user)
    response = client.get(reverse("oral_rounds:team-schedule"))
    assert response.status_code == 200
    assert "Won" in response.content.decode()

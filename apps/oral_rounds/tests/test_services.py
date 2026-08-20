from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.common.tests.helpers import ADMIN_PREFIX, JUDGE_PREFIX, REP_PREFIX, next_phone
from apps.competitions.services import create_season_with_defaults
from apps.institutions.models import Institution
from apps.judges.models import ConflictDeclaration, JudgeProfile, JudgeStatus
from apps.oral_rounds import services
from apps.oral_rounds.models import (
    RoundStage,
    RoundStatus,
    StageType,
    TimerSegment,
    TimerStatus,
)
from apps.teams.models import Team, TeamStatus

pytestmark = pytest.mark.django_db

ORAL_SCORES = {
    "legal_knowledge_score": "13",
    "answers_score": "12.5",
    "advocacy_score": "14",
    "rebuttal_score": "11",
    "etiquette_score": "15",
}  # jami 65.5


@pytest.fixture
def season():
    return create_season_with_defaults(name="S26", year=2026, slug="s26")


@pytest.fixture
def admin():
    return User.objects.create_user(phone=next_phone(ADMIN_PREFIX), password="x", role=Roles.ADMIN)


def make_team(season, idx, institution=None):
    rep = User.objects.create_user(phone=next_phone(REP_PREFIX), password="x", role=Roles.TEAM)
    return Team.objects.create(
        season=season,
        name=f"Team {idx}",
        representative_user=rep,
        status=TeamStatus.APPROVED,
        anonymous_code=f"IDL-2026-A{idx:04d}",
        institution=institution,
    )


def make_judge(idx, max_oral=4):
    user = User.objects.create_user(phone=next_phone(JUDGE_PREFIX), password="x", role=Roles.JUDGE)
    return JudgeProfile.objects.create(
        user=user, status=JudgeStatus.APPROVED, max_oral_rounds=max_oral
    )


def make_stage(season, judge_count=3, order=1, stage_type=StageType.QUALIFYING):
    return RoundStage.objects.create(
        season=season, name=f"Stage {order}", order=order, type=stage_type, judge_count=judge_count
    )


# -- Pairing -------------------------------------------------------------------


def test_qualifying_pairing_even_teams(season, admin):
    stage = make_stage(season)
    for i in range(6):
        make_team(season, i + 1)
    report = services.generate_qualifying_pairings(stage, actor=admin)
    assert report["created"] == 3
    assert not report["unpaired"]
    seen = set()
    for r in stage.rounds.all():
        assert r.claimant_team_id != r.respondent_team_id
        seen.add(r.claimant_team_id)
        seen.add(r.respondent_team_id)
    assert len(seen) == 6


def test_qualifying_pairing_odd_leaves_one(season, admin):
    stage = make_stage(season)
    for i in range(5):
        make_team(season, i + 1)
    report = services.generate_qualifying_pairings(stage, actor=admin)
    assert report["created"] == 2
    assert len(report["unpaired"]) == 1


def test_qualifying_avoids_same_institution(season, admin):
    season.settings = {"max_teams_per_university": 2}
    season.save(update_fields=["settings"])
    stage = make_stage(season)
    uni_a = Institution.get_or_create_by_name("University A")
    uni_b = Institution.get_or_create_by_name("University B")
    make_team(season, 1, uni_a)
    make_team(season, 2, uni_a)
    make_team(season, 3, uni_b)
    make_team(season, 4, uni_b)
    services.generate_qualifying_pairings(stage, actor=admin)
    for r in stage.rounds.all():
        assert r.claimant_team.institution_id != r.respondent_team.institution_id


def test_seeded_pairing_top_vs_bottom(season, admin):
    stage = make_stage(season, order=2, stage_type=StageType.SEMIFINAL)
    teams = [make_team(season, i + 1) for i in range(4)]
    ranked_ids = [t.pk for t in teams]
    services.generate_seeded_pairings(stage, ranked_ids, actor=admin)
    rounds = list(stage.rounds.order_by("round_number"))
    assert rounds[0].claimant_team == teams[0] and rounds[0].respondent_team == teams[3]
    assert rounds[1].claimant_team == teams[1] and rounds[1].respondent_team == teams[2]


def test_pairing_blocked_when_rounds_exist(season, admin):
    stage = make_stage(season)
    for i in range(2):
        make_team(season, i + 1)
    services.generate_qualifying_pairings(stage, actor=admin)
    with pytest.raises(ValidationError, match="already has rounds"):
        services.generate_qualifying_pairings(stage, actor=admin)


# -- Raund hakamlari ------------------------------------------------------------


def make_round(season, admin, judge_count=3):
    stage = make_stage(season, judge_count=judge_count)
    make_team(season, 1)
    make_team(season, 2)
    services.generate_qualifying_pairings(stage, actor=admin)
    return stage.rounds.first()


def test_assign_odd_judges(season, admin):
    oral_round = make_round(season, admin)
    for i in range(4):
        make_judge(i + 1)
    created = services.assign_round_judges(oral_round, actor=admin)
    assert len(created) == 3
    assert oral_round.judges.filter(is_presiding=True).count() == 1


def test_assign_respects_conflict(season, admin):
    oral_round = make_round(season, admin)
    conflicted = make_judge(1)
    for i in range(3):
        make_judge(i + 2)
    ConflictDeclaration.objects.create(
        season=season,
        judge=conflicted,
        team=oral_round.claimant_team,
        has_conflict=True,
    )
    services.assign_round_judges(oral_round, actor=admin)
    assert conflicted.pk not in set(oral_round.judges.values_list("judge_id", flat=True))


def test_even_judge_count_rejected(season, admin):
    oral_round = make_round(season, admin, judge_count=4)
    for i in range(4):
        make_judge(i + 1)
    with pytest.raises(ValidationError, match="odd"):
        services.assign_round_judges(oral_round, actor=admin)


# -- Taymer ---------------------------------------------------------------------


def test_timer_lifecycle_with_pause(season, admin):
    oral_round = make_round(season, admin)
    timers = services.create_timers(oral_round)
    assert len(timers) == 4
    timer = oral_round.timers.get(segment=TimerSegment.CLAIMANT_MAIN)
    assert timer.allocated_seconds == 15 * 60

    services.timer_action(timer, "start", operator="Volunteer")
    assert timer.status == TimerStatus.RUNNING

    services.timer_action(timer, "pause", operator="Volunteer")
    assert timer.status == TimerStatus.PAUSED

    # pauza vaqtini sun'iy uzaytiramiz
    timer.last_paused_at = timezone.now() - timedelta(seconds=30)
    timer.save(update_fields=["last_paused_at"])
    services.timer_action(timer, "resume", operator="Volunteer")
    assert timer.paused_seconds >= 30

    services.timer_action(timer, "finish", operator="Volunteer")
    assert timer.status == TimerStatus.FINISHED
    assert len(timer.audit_data) == 4

    # reload'da tiklanish: elapsed server ma'lumotidan hisoblanadi
    timer.started_at = timezone.now() - timedelta(seconds=100)
    timer.finished_at = timezone.now()
    timer.paused_seconds = 40
    timer.save()
    assert services.elapsed_seconds(timer) == 60


def test_timer_invalid_transitions(season, admin):
    oral_round = make_round(season, admin)
    services.create_timers(oral_round)
    timer = oral_round.timers.first()
    with pytest.raises(ValidationError):
        services.timer_action(timer, "pause")
    services.timer_action(timer, "start")
    with pytest.raises(ValidationError):
        services.timer_action(timer, "start")


def test_operator_token(season, admin):
    oral_round = make_round(season, admin)
    raw = services.issue_operator_token(oral_round, actor=admin, hours=1)
    oral_round.refresh_from_db()
    assert services.verify_operator_token(oral_round, raw)
    assert not services.verify_operator_token(oral_round, "wrong-token")

    oral_round.operator_token_expires_at = timezone.now() - timedelta(minutes=1)
    oral_round.save(update_fields=["operator_token_expires_at"])
    assert not services.verify_operator_token(oral_round, raw)


# -- Og'zaki baholash -----------------------------------------------------------


def submit_all(oral_round, scores_claimant, scores_respondent, admin):
    for round_judge in oral_round.judges.select_related("judge"):
        services.submit_oral_evaluation(
            oral_round,
            round_judge.judge,
            oral_round.claimant_team,
            scores_claimant,
            "",
            actor=round_judge.judge.user,
        )
        services.submit_oral_evaluation(
            oral_round,
            round_judge.judge,
            oral_round.respondent_team,
            scores_respondent,
            "",
            actor=round_judge.judge.user,
        )


def test_oral_scores_validated(season, admin):
    oral_round = make_round(season, admin)
    for i in range(3):
        make_judge(i + 1)
    services.assign_round_judges(oral_round, actor=admin)
    judge = oral_round.judges.first().judge
    bad = dict(ORAL_SCORES, advocacy_score="16")
    with pytest.raises(ValidationError, match="between 0 and 15"):
        services.submit_oral_evaluation(
            oral_round, judge, oral_round.claimant_team, bad, "", actor=judge.user
        )


def test_unassigned_judge_rejected(season, admin):
    oral_round = make_round(season, admin)
    outsider = make_judge(99)
    with pytest.raises(ValidationError, match="not assigned"):
        services.submit_oral_evaluation(
            oral_round, outsider, oral_round.claimant_team, ORAL_SCORES, "", actor=outsider.user
        )


def test_winner_suggestion_and_finalize(season, admin):
    oral_round = make_round(season, admin)
    for i in range(3):
        make_judge(i + 1)
    services.assign_round_judges(oral_round, actor=admin)

    with pytest.raises(ValidationError, match="Not all evaluations"):
        services.finalize_round(oral_round, actor=admin)

    low = dict.fromkeys(ORAL_SCORES, "10")
    submit_all(oral_round, ORAL_SCORES, low, admin)

    assert services.round_team_average(oral_round, oral_round.claimant_team) == Decimal("65.5")
    assert services.round_team_average(oral_round, oral_round.respondent_team) == Decimal("50")
    assert services.suggest_winner(oral_round) == oral_round.claimant_team

    services.finalize_round(oral_round, actor=admin)
    oral_round.refresh_from_db()
    assert oral_round.status == RoundStatus.FINALIZED
    assert oral_round.winner_team == oral_round.claimant_team


def test_tie_requires_admin_choice(season, admin):
    oral_round = make_round(season, admin)
    make_judge(1)
    stage = oral_round.stage
    stage.judge_count = 1
    stage.save(update_fields=["judge_count"])
    services.assign_round_judges(oral_round, actor=admin)
    submit_all(oral_round, ORAL_SCORES, ORAL_SCORES, admin)

    assert services.suggest_winner(oral_round) is None
    with pytest.raises(ValidationError, match="Tie"):
        services.finalize_round(oral_round, actor=admin)
    services.finalize_round(oral_round, actor=admin, winner=oral_round.respondent_team)
    oral_round.refresh_from_db()
    assert oral_round.winner_team == oral_round.respondent_team

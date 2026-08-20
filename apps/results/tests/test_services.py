from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.accounts.models import Roles, User
from apps.appeals.services import apply_penalty
from apps.common.tests.helpers import ADMIN_PREFIX, REP_PREFIX, next_phone
from apps.competitions.services import create_season_with_defaults
from apps.results import services
from apps.results.models import ResultStatus, TeamSeasonResult
from apps.teams.models import Team, TeamStatus

pytestmark = pytest.mark.django_db


@pytest.fixture
def season():
    return create_season_with_defaults(name="S26", year=2026, slug="s26")


@pytest.fixture
def admin():
    return User.objects.create_user(phone=next_phone(ADMIN_PREFIX), password="x", role=Roles.ADMIN)


def make_team(season, idx):
    rep = User.objects.create_user(phone=next_phone(REP_PREFIX), password="x", role=Roles.TEAM)
    return Team.objects.create(
        season=season,
        name=f"Team {idx}",
        representative_user=rep,
        status=TeamStatus.APPROVED,
        anonymous_code=f"IDL-2026-A{idx:04d}",
    )


def fake_components(monkeypatch, mapping):
    """team.pk → (written_percent, oral_percent, wins)."""

    def written(team):
        wp = mapping[team.pk][0]
        return {"complete": wp is not None, "raw": wp, "percent": wp}

    def oral(team):
        op = mapping[team.pk][1]
        return {"complete": op is not None, "raw": op, "percent": op}

    monkeypatch.setattr(services, "team_written_component", written)
    monkeypatch.setattr(services, "team_oral_component", oral)
    monkeypatch.setattr(services, "team_wins", lambda team: mapping[team.pk][2])


def test_final_score_30_70(season, admin, monkeypatch):
    team = make_team(season, 1)
    fake_components(monkeypatch, {team.pk: (Decimal("80"), Decimal("90"), 2)})
    result = services.calculate_team_result(team)
    # 80*0.30 + 90*0.70 = 24 + 63 = 87
    assert result.final_score == Decimal("87.00")
    assert result.wins == 2
    assert result.status == ResultStatus.CALCULATED


def test_penalties_subtracted_with_floor(season, admin, monkeypatch):
    team = make_team(season, 1)
    fake_components(monkeypatch, {team.pk: (Decimal("10"), Decimal("10"), 0)})
    apply_penalty(team=team, points="50", reason="ethics violation", actor=admin)
    result = services.calculate_team_result(team)
    assert result.final_score == Decimal("0")  # 10 - 50 → floor 0
    assert result.penalty_points == Decimal("50")


def test_incomplete_components_give_null_score(season, monkeypatch):
    team = make_team(season, 1)
    fake_components(monkeypatch, {team.pk: (None, Decimal("90"), 0)})
    result = services.calculate_team_result(team)
    assert result.final_score is None


def test_ranking_with_tie_break(season, admin, monkeypatch):
    a = make_team(season, 1)
    b = make_team(season, 2)
    c = make_team(season, 3)
    # a va b final teng (87), lekin b ning og'zaki foizi yuqori → b birinchi
    fake_components(
        monkeypatch,
        {
            a.pk: (Decimal("94"), Decimal("84"), 1),  # 28.2+58.8=87
            b.pk: (Decimal("80"), Decimal("90"), 1),  # 24+63=87
            c.pk: (Decimal("50"), Decimal("50"), 0),  # 50
        },
    )
    ranked = services.calculate_season_results(season, actor=admin)
    assert [r.team_id for r in ranked] == [b.pk, a.pk, c.pk]
    assert ranked[0].rank == 1 and ranked[0].tie_broken_by == ""
    assert ranked[1].rank == 2 and ranked[1].tie_broken_by == "oral"
    assert ranked[2].tie_broken_by == ""


def test_result_workflow_order(season, admin, monkeypatch):
    team = make_team(season, 1)
    fake_components(monkeypatch, {team.pk: (Decimal("80"), Decimal("90"), 1)})
    services.calculate_season_results(season, actor=admin)

    with pytest.raises(ValidationError, match="Cannot move"):
        services.set_results_status(season, ResultStatus.PUBLISHED, actor=admin)

    services.set_results_status(season, ResultStatus.UNDER_REVIEW, actor=admin)
    services.set_results_status(season, ResultStatus.APPROVED, actor=admin)
    services.set_results_status(season, ResultStatus.PUBLISHED, actor=admin)
    result = TeamSeasonResult.objects.get(season=season, team=team)
    assert result.status == ResultStatus.PUBLISHED
    assert result.published_at is not None

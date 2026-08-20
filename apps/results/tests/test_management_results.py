"""Admin results dashboard + awards management UI tests (TZ FR-RES-001..007).

Uses the real `config.urls` (ROOT_URLCONF) — no `pytest.mark.urls` override.
`apps.results.management_urls` is not yet wired into `config/urls.py`
(integration step, out of this task's file ownership — see the docstring in
`apps/results/management_urls.py`). Until
`path("", include("apps.results.management_urls"))` is added there, the
`results_mgmt:*` names won't resolve and these tests will fail with
`NoReverseMatch`; that is expected until the integration step runs (mirrors
`apps/oral_rounds/tests/test_management_rounds.py`).
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.urls import reverse

from apps.accounts.models import Roles, User
from apps.common.tests.helpers import ADMIN_PREFIX, REP_PREFIX, next_phone
from apps.competitions.services import create_season_with_defaults
from apps.results import services
from apps.results.models import Award, AwardType, ResultStatus, TeamSeasonResult
from apps.teams.models import Team, TeamStatus

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"  # noqa: S105 — test fixture, not a real secret


@pytest.fixture
def season():
    return create_season_with_defaults(name="S26-Results", year=2026, slug="s26-results")


@pytest.fixture
def admin(client) -> User:
    user = User.objects.create_user(
        phone=next_phone(ADMIN_PREFIX), password=PASSWORD, role=Roles.ADMIN
    )
    client.force_login(user)
    return user


def make_team(season, idx: int = 1) -> Team:
    rep = User.objects.create_user(phone=next_phone(REP_PREFIX), password=PASSWORD, role=Roles.TEAM)
    return Team.objects.create(
        season=season,
        name=f"Team {idx}",
        representative_user=rep,
        status=TeamStatus.APPROVED,
        anonymous_code=f"IDL-2026-A{idx:04d}",
    )


def fake_components(monkeypatch, mapping):
    """team.pk -> (written_percent, oral_percent, wins), same helper as
    apps.results.tests.test_services (calculation internals aren't this
    task's concern, just wiring the view to the real service)."""

    def written(team):
        wp = mapping[team.pk][0]
        return {"complete": wp is not None, "raw": wp, "percent": wp}

    def oral(team):
        op = mapping[team.pk][1]
        return {"complete": op is not None, "raw": op, "percent": op}

    monkeypatch.setattr(services, "team_written_component", written)
    monkeypatch.setattr(services, "team_oral_component", oral)
    monkeypatch.setattr(services, "team_wins", lambda team: mapping[team.pk][2])


# -- Access control ------------------------------------------------------------------


def test_admin_sees_dashboard(client, admin, season):
    response = client.get(reverse("results_mgmt:dashboard"), {"season": str(season.pk)})
    assert response.status_code == 200


def test_team_role_forbidden(client, season):
    team_user = User.objects.create_user(
        phone=next_phone(REP_PREFIX), password=PASSWORD, role=Roles.TEAM
    )
    client.force_login(team_user)

    response = client.get(reverse("results_mgmt:dashboard"))

    assert response.status_code == 403


# -- Calculate results (FR-RES-004,005) ----------------------------------------------


def test_calculate_results_via_post(client, admin, season, monkeypatch):
    team = make_team(season, 1)
    fake_components(monkeypatch, {team.pk: (Decimal("80"), Decimal("90"), 1)})

    response = client.post(
        reverse("results_mgmt:calculate"), {"season": str(season.pk)}, follow=True
    )

    assert response.status_code == 200
    result = TeamSeasonResult.objects.get(season=season, team=team)
    assert result.final_score == Decimal("87.00")
    page_messages = " ".join(str(m) for m in response.context["messages"])
    assert "Calculated results for 1 team" in page_messages


# -- Workflow progression + publish gate (FR-RES-006) ---------------------------------


def test_publish_blocked_before_approve(client, admin, season, monkeypatch):
    team = make_team(season, 1)
    fake_components(monkeypatch, {team.pk: (Decimal("80"), Decimal("90"), 1)})
    services.calculate_season_results(season, actor=admin)

    # Trying to jump straight to published (skipping under_review/approved) is
    # rejected server-side by the service's workflow-order check.
    response = client.post(
        reverse("results_mgmt:advance"),
        {
            "season": str(season.pk),
            "target_status": ResultStatus.PUBLISHED,
            "confirm_publish": "on",
        },
        follow=True,
    )

    assert response.status_code == 200
    result = TeamSeasonResult.objects.get(season=season, team=team)
    assert result.status == ResultStatus.CALCULATED


def test_workflow_progression_and_publish_requires_confirmation(client, admin, season, monkeypatch):
    team = make_team(season, 1)
    fake_components(monkeypatch, {team.pk: (Decimal("80"), Decimal("90"), 1)})
    services.calculate_season_results(season, actor=admin)

    def advance(target_status, **extra):
        return client.post(
            reverse("results_mgmt:advance"),
            {"season": str(season.pk), "target_status": target_status, **extra},
            follow=True,
        )

    advance(ResultStatus.UNDER_REVIEW)
    advance(ResultStatus.APPROVED)

    # Publish without the confirmation checkbox is refused, even though the
    # workflow order would otherwise allow it (server-side check, not just a
    # hidden button — TZ §18.2).
    unconfirmed = advance(ResultStatus.PUBLISHED)
    assert unconfirmed.status_code == 200
    result = TeamSeasonResult.objects.get(season=season, team=team)
    assert result.status == ResultStatus.APPROVED

    confirmed = advance(ResultStatus.PUBLISHED, confirm_publish="on")
    assert confirmed.status_code == 200
    result.refresh_from_db()
    assert result.status == ResultStatus.PUBLISHED
    assert result.published_at is not None


# -- Awards (FR-RES-007) --------------------------------------------------------------


def test_award_create(client, admin, season):
    team = make_team(season, 1)

    response = client.post(
        reverse("results_mgmt:award-add"),
        {
            "season": str(season.pk),
            "type": AwardType.BEST_MEMORANDUM,
            "title_uz": "Best Memorandum 2026",
            "title_ru": "",
            "title_en": "",
            "team": str(team.pk),
            "team_member": "",
            "description_uz": "",
            "description_ru": "",
            "description_en": "",
            "is_published": "on",
        },
        follow=True,
    )

    assert response.status_code == 200
    award = Award.objects.get(season=season, title_uz="Best Memorandum 2026")
    assert award.team_id == team.pk
    assert award.is_published is True

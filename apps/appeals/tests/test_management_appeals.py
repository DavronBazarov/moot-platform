"""Admin appeals/penalties management UI tests (TZ FR-APL-003..005).

Uses the real `config.urls` (ROOT_URLCONF) — no `pytest.mark.urls` override.
`apps.appeals.management_urls` is not yet wired into `config/urls.py`
(integration step, out of this task's file ownership — see the docstring in
`apps/appeals/management_urls.py`). Until
`path("", include("apps.appeals.management_urls"))` is added there, the
`appeals_mgmt:*` names won't resolve and these tests will fail with
`NoReverseMatch`; that is expected until the integration step runs (mirrors
`apps/oral_rounds/tests/test_management_rounds.py`).
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.accounts.models import Roles, User
from apps.appeals.models import Appeal, AppealEvidence, AppealStatus, Penalty
from apps.appeals.services import apply_penalty, set_appeal_status, submit_appeal
from apps.common.tests.helpers import ADMIN_PREFIX, REP_PREFIX, next_phone
from apps.competitions.services import create_season_with_defaults
from apps.teams.models import Team, TeamStatus

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"  # noqa: S105 — test fixture, not a real secret


@pytest.fixture
def season():
    return create_season_with_defaults(name="S26-Appeals", year=2026, slug="s26-appeals")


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


def make_appeal(team) -> Appeal:
    return submit_appeal(team, description="A rule was broken during the round.")


# -- Access control ------------------------------------------------------------------


def test_admin_sees_appeals_list(client, admin, season):
    make_appeal(make_team(season))

    response = client.get(reverse("appeals_mgmt:list"))

    assert response.status_code == 200


def test_team_role_forbidden(client, season):
    team_user = User.objects.create_user(
        phone=next_phone(REP_PREFIX), password=PASSWORD, role=Roles.TEAM
    )
    client.force_login(team_user)

    response = client.get(reverse("appeals_mgmt:list"))

    assert response.status_code == 403


# -- Review flow: under_review -> satisfied + penalty (FR-APL-003,004) ---------------


def test_review_to_satisfied_and_apply_penalty(client, admin, season):
    team = make_team(season)
    appeal = make_appeal(team)
    set_appeal_status(appeal, AppealStatus.UNDER_REVIEW, actor=admin)

    status_response = client.post(
        reverse("appeals_mgmt:status", args=[appeal.pk]),
        {"new_status": AppealStatus.SATISFIED, "decision": "The complaint is upheld."},
        follow=True,
    )
    assert status_response.status_code == 200
    appeal.refresh_from_db()
    assert appeal.status == AppealStatus.SATISFIED
    assert appeal.decision == "The complaint is upheld."
    assert appeal.decided_by_id == admin.pk

    penalty_response = client.post(
        reverse("appeals_mgmt:penalty-add", args=[appeal.pk]),
        {"points": "5", "type": "rule_violation", "reason": "Confirmed rule violation."},
        follow=True,
    )
    assert penalty_response.status_code == 200
    penalty = Penalty.objects.get(appeal=appeal)
    assert penalty.points == Decimal("5.00")
    assert penalty.team_id == team.pk
    assert penalty.is_active is True


def test_satisfied_requires_decision_text(client, admin, season):
    appeal = make_appeal(make_team(season))
    set_appeal_status(appeal, AppealStatus.UNDER_REVIEW, actor=admin)

    response = client.post(
        reverse("appeals_mgmt:status", args=[appeal.pk]),
        {"new_status": AppealStatus.SATISFIED, "decision": ""},
        follow=True,
    )

    assert response.status_code == 200
    appeal.refresh_from_db()
    assert appeal.status == AppealStatus.UNDER_REVIEW


def test_penalty_deactivate(client, admin, season):
    team = make_team(season)
    appeal = make_appeal(team)
    penalty = apply_penalty(team=team, points="3", reason="late filing", actor=admin, appeal=appeal)

    response = client.post(
        reverse("appeals_mgmt:penalty-deactivate", args=[penalty.pk]),
        {"reason": "Overturned on further review."},
        follow=True,
    )

    assert response.status_code == 200
    penalty.refresh_from_db()
    assert penalty.is_active is False


# -- Evidence download: admin-only (TZ §18.4) ----------------------------------------


def test_evidence_download_admin_only(client, admin, season):
    appeal = make_appeal(make_team(season))
    evidence = AppealEvidence.objects.create(
        appeal=appeal,
        file=SimpleUploadedFile(
            "proof.pdf", b"%PDF-1.4 fake evidence", content_type="application/pdf"
        ),
        description="Screenshot of the violation",
    )

    admin_response = client.get(reverse("appeals_mgmt:evidence-download", args=[evidence.pk]))
    assert admin_response.status_code == 200
    assert "attachment" in admin_response["Content-Disposition"]

    team_user = User.objects.create_user(
        phone=next_phone(REP_PREFIX), password=PASSWORD, role=Roles.TEAM
    )
    client.force_login(team_user)
    forbidden_response = client.get(reverse("appeals_mgmt:evidence-download", args=[evidence.pk]))
    assert forbidden_response.status_code == 403

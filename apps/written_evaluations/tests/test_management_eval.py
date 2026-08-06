"""Admin assignment/monitoring UI tests (TZ FR-ASG-002..004, FR-WEV-004..006,
PLAN task 62).

Uses the real `config.urls` (ROOT_URLCONF) — no `pytest.mark.urls` override.
`apps.written_evaluations.management_urls` is not yet wired into
`config/urls.py` (that file is owned by another agent/integration step — see
the docstring in `apps/written_evaluations/management_urls.py`). Until
`path("", include("apps.written_evaluations.management_urls"))` is added
there, the `wev_mgmt:*` names won't resolve and these tests will fail with
`NoReverseMatch`; that's expected until the integration step runs.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models import Count
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.competitions.models import DeadlineType, SeasonDeadline
from apps.competitions.services import create_season_with_defaults
from apps.judges.models import JudgeProfile, JudgeStatus
from apps.memorandums import services as memo_services
from apps.memorandums.models import Side
from apps.teams.models import Team, TeamStatus
from apps.written_evaluations import services
from apps.written_evaluations.models import AssignmentStatus, WrittenAssignment

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"  # noqa: S105 — test fixture, not a real secret

GOOD_SCORES = {
    "legal_analysis_score": "9.5",
    "facts_score": "4",
    "sources_score": "3",
    "structure_score": "4.5",
    "formatting_score": "6",
}
LOW_SCORES = {
    "legal_analysis_score": "5",
    "facts_score": "2",
    "sources_score": "1",
    "structure_score": "2",
    "formatting_score": "3",
}


@pytest.fixture
def season():
    season = create_season_with_defaults(name="S26-Eval", year=2026, slug="s26-eval")
    SeasonDeadline.objects.create(
        season=season,
        type=DeadlineType.CLAIMANT_MEMORANDUM,
        ends_at=timezone.now() + timedelta(hours=1),
    )
    SeasonDeadline.objects.create(
        season=season,
        type=DeadlineType.WRITTEN_EVALUATION,
        ends_at=timezone.now() + timedelta(days=7),
    )
    return season


@pytest.fixture
def admin(client) -> User:
    user = User.objects.create_user(email="admin@example.com", password=PASSWORD, role=Roles.ADMIN)
    client.force_login(user)
    return user


def make_judge(email: str, max_written: int = 4) -> JudgeProfile:
    user = User.objects.create_user(email=email, password=PASSWORD, role=Roles.JUDGE)
    return JudgeProfile.objects.create(
        user=user, status=JudgeStatus.APPROVED, max_written_assignments=max_written
    )


def make_team_with_memo(season, idx: int, monkeypatch):
    """Mirrors `apps/written_evaluations/tests/test_services.py`'s fixture
    helper: an approved team with a submitted claimant memorandum."""
    from apps.memorandums import tasks

    monkeypatch.setattr(tasks, "_check_pdf_metadata", lambda f, w: [])
    monkeypatch.setattr(tasks, "_check_docx_metadata", lambda f, w: [])
    code = f"IDL-2026-A{idx:04d}"
    rep = User.objects.create_user(email=f"rep{idx}@e.com", password=PASSWORD, role=Roles.TEAM)
    team = Team.objects.create(
        season=season,
        name=f"Team {idx}",
        representative_user=rep,
        contact_email=rep.email,
        status=TeamStatus.APPROVED,
        anonymous_code=code,
    )
    memorandum = memo_services.get_or_create_memorandum(team, Side.CLAIMANT)
    memo_services.upload_version(
        memorandum,
        SimpleUploadedFile(f"{code}.pdf", b"%PDF"),
        SimpleUploadedFile(f"{code}.docx", b"PK"),
        actor=rep,
    )
    memorandum.refresh_from_db()
    return team, memorandum


# -- Access control ------------------------------------------------------------------


def test_admin_sees_dashboard(client, admin, season):
    response = client.get(reverse("wev_mgmt:list"))
    assert response.status_code == 200


def test_team_role_forbidden_on_dashboard(client, season):
    team_user = User.objects.create_user(
        email="team@example.com", password=PASSWORD, role=Roles.TEAM
    )
    client.force_login(team_user)

    response = client.get(reverse("wev_mgmt:list"))

    assert response.status_code == 403


def test_team_role_forbidden_on_scores(client, season):
    team_user = User.objects.create_user(
        email="team-scores@example.com", password=PASSWORD, role=Roles.TEAM
    )
    client.force_login(team_user)

    response = client.get(reverse("wev_mgmt:scores"))

    assert response.status_code == 403


# -- Assign judges ---------------------------------------------------------------------


def test_assign_judges_creates_two_per_memorandum_and_reports(client, admin, season, monkeypatch):
    for i in range(2):
        make_team_with_memo(season, i + 1, monkeypatch)
    for i in range(3):
        make_judge(f"judge{i}@e.com")

    response = client.post(reverse("wev_mgmt:assign"), {"season": str(season.pk)}, follow=True)

    assert response.status_code == 200
    per_memo = (
        WrittenAssignment.objects.values("memorandum")
        .annotate(n=Count("id"))
        .values_list("n", flat=True)
    )
    assert set(per_memo) == {2}
    page_messages = [str(m) for m in response.context["messages"]]
    assert any("Assigned 4" in m for m in page_messages)


def test_assign_judges_reports_skipped(client, admin, season, monkeypatch):
    make_team_with_memo(season, 1, monkeypatch)
    make_team_with_memo(season, 2, monkeypatch)
    make_judge("a@e.com", max_written=1)
    make_judge("b@e.com", max_written=1)

    response = client.post(reverse("wev_mgmt:assign"), {"season": str(season.pk)}, follow=True)

    assert response.status_code == 200
    page_messages = " ".join(str(m) for m in response.context["messages"])
    assert "eligible judges" in page_messages


# -- Assignment detail & reassign --------------------------------------------------------


def test_assignment_detail_renders(client, admin, season, monkeypatch):
    _, memorandum = make_team_with_memo(season, 1, monkeypatch)
    make_judge("a@e.com")
    make_judge("b@e.com")
    services.assign_judges(season, actor=admin)
    assignment = WrittenAssignment.objects.filter(memorandum=memorandum).first()

    response = client.get(reverse("wev_mgmt:assignment", args=[assignment.pk]))

    assert response.status_code == 200


def test_reassign_switches_judge_keeping_history(client, admin, season, monkeypatch):
    _, memorandum = make_team_with_memo(season, 1, monkeypatch)
    make_judge("a@e.com")
    make_judge("b@e.com")
    services.assign_judges(season, actor=admin)
    old = WrittenAssignment.objects.filter(memorandum=memorandum).first()
    new_judge = make_judge("c@e.com")

    response = client.post(
        reverse("wev_mgmt:reassign", args=[old.pk]),
        {"judge": str(new_judge.pk), "reason": "illness"},
    )

    assert response.status_code == 302
    old.refresh_from_db()
    assert old.status == AssignmentStatus.REASSIGNED
    new = WrittenAssignment.objects.get(reassigned_from=old)
    assert new.judge_id == new_judge.pk
    assert new.status == AssignmentStatus.ASSIGNED
    # History is preserved, not deleted: old row + new row + the untouched peer.
    assert WrittenAssignment.objects.filter(memorandum=memorandum).count() == 3


# -- Reopen (FR-WEV-004) ------------------------------------------------------------------


def test_reopen_unlocks_evaluation(client, admin, season, monkeypatch):
    _, memorandum = make_team_with_memo(season, 1, monkeypatch)
    make_judge("a@e.com")
    make_judge("b@e.com")
    services.assign_judges(season, actor=admin)
    assignment = WrittenAssignment.objects.filter(memorandum=memorandum).first()
    evaluation = services.save_evaluation(
        assignment, GOOD_SCORES, "solid work", actor=assignment.judge.user, submit=True
    )
    assert evaluation.submitted_at is not None

    response = client.post(
        reverse("wev_mgmt:reopen", args=[evaluation.pk]),
        {"reason": "scoring error"},
    )

    assert response.status_code == 302
    evaluation.refresh_from_db()
    assert evaluation.submitted_at is None
    assignment.refresh_from_db()
    assert assignment.status == AssignmentStatus.ASSIGNED


def test_reopen_without_reason_errors(client, admin, season, monkeypatch):
    _, memorandum = make_team_with_memo(season, 1, monkeypatch)
    make_judge("a@e.com")
    make_judge("b@e.com")
    services.assign_judges(season, actor=admin)
    assignment = WrittenAssignment.objects.filter(memorandum=memorandum).first()
    evaluation = services.save_evaluation(
        assignment, GOOD_SCORES, "", actor=assignment.judge.user, submit=True
    )

    response = client.post(reverse("wev_mgmt:reopen", args=[evaluation.pk]), {"reason": ""})

    assert response.status_code == 302
    evaluation.refresh_from_db()
    assert evaluation.submitted_at is not None


# -- Scores overview (FR-WEV-005,006) ---------------------------------------------------------


def test_scores_page_shows_average_and_final_for_completed_pair(client, admin, season, monkeypatch):
    _, memorandum = make_team_with_memo(season, 1, monkeypatch)
    make_judge("a@e.com")
    make_judge("b@e.com")
    services.assign_judges(season, actor=admin)
    assignments = list(WrittenAssignment.objects.filter(memorandum=memorandum))
    services.save_evaluation(
        assignments[0], GOOD_SCORES, "", actor=assignments[0].judge.user, submit=True
    )  # total 27
    services.save_evaluation(
        assignments[1], LOW_SCORES, "", actor=assignments[1].judge.user, submit=True
    )  # total 13

    response = client.get(reverse("wev_mgmt:scores"), {"season": str(season.pk)})

    assert response.status_code == 200
    body = response.content.decode()
    assert "Complete" in body
    assert "20" in body  # average == final == 20 (no penalty)

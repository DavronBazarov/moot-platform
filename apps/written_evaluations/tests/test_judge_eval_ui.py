"""Tests for the judge-facing written evaluation UI (TZ FR-WEV-001..004, §15.3, §18.3).

Uses the real `config.urls` (ROOT_URLCONF) — no `pytest.mark.urls` override.
`apps.written_evaluations.urls` is not yet wired into `config/urls.py` (that
file is outside this app's ownership — see the docstring in
`apps.written_evaluations.urls`). Until
`path("", include("apps.written_evaluations.urls"))` is added there, the
`written_evaluations:*` names won't resolve and these tests will fail with
`NoReverseMatch`; that's expected until the integration step runs. Mirrors
`apps.memorandums.tests.test_management_memoranda`.
"""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.audit.models import AuditLog
from apps.common.tests.helpers import ADMIN_PREFIX, JUDGE_PREFIX, REP_PREFIX, next_phone
from apps.competitions.models import DeadlineType, SeasonDeadline
from apps.competitions.services import create_season_with_defaults
from apps.institutions.models import Institution
from apps.judges.models import JudgeProfile, JudgeStatus
from apps.memorandums import services as memo_services
from apps.memorandums.models import Side
from apps.teams.models import Team, TeamStatus
from apps.written_evaluations import services
from apps.written_evaluations.models import AssignmentStatus, WrittenAssignment

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"

GOOD_SCORES = {
    "legal_analysis_score": "9.5",
    "facts_score": "4",
    "sources_score": "3",
    "structure_score": "4.5",
    "formatting_score": "6",
}


# -- Fixtures / helpers ---------------------------------------------------------


@pytest.fixture
def season():
    season = create_season_with_defaults(name="S26", year=2026, slug="s26-wev-ui")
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
def admin():
    return User.objects.create_user(
        phone=next_phone(ADMIN_PREFIX), password=PASSWORD, role=Roles.ADMIN
    )


def make_judge(max_written: int = 4) -> JudgeProfile:
    user = User.objects.create_user(
        phone=next_phone(JUDGE_PREFIX), password=PASSWORD, role=Roles.JUDGE
    )
    return JudgeProfile.objects.create(
        user=user, status=JudgeStatus.APPROVED, max_written_assignments=max_written
    )


def make_team_with_memo(
    season,
    idx: int,
    monkeypatch,
    team_name: str | None = None,
    institution: Institution | None = None,
):
    from apps.memorandums import tasks

    monkeypatch.setattr(tasks, "_check_pdf_metadata", lambda f, w: [])
    monkeypatch.setattr(tasks, "_check_docx_metadata", lambda f, w: [])
    code = f"IDL-2026-A{idx:04d}"
    rep = User.objects.create_user(phone=next_phone(REP_PREFIX), password=PASSWORD, role=Roles.TEAM)
    team = Team.objects.create(
        season=season,
        name=team_name or f"Team {idx}",
        institution=institution,
        representative_user=rep,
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


def assign_one(season, admin, monkeypatch, idx: int = 1, team_name=None, institution=None):
    """One memorandum, two approved judges, auto-assigned; returns (memorandum, [assignments])."""
    _, memorandum = make_team_with_memo(
        season, idx, monkeypatch, team_name=team_name, institution=institution
    )
    make_judge()
    make_judge()
    services.assign_judges(season, actor=admin)
    assignments = list(
        WrittenAssignment.objects.filter(memorandum=memorandum).select_related("judge__user")
    )
    return memorandum, assignments


def login_as_judge(client, assignment: WrittenAssignment) -> None:
    client.force_login(assignment.judge.user)


# -- Access control -----------------------------------------------------------


def test_assignments_list_requires_login(client):
    response = client.get(reverse("written_evaluations:assignments"))
    assert response.status_code == 302
    assert reverse("accounts:login") in response.url


def test_assignments_list_requires_judge_role(client, season):
    team_user = User.objects.create_user(
        phone=next_phone(REP_PREFIX), password=PASSWORD, role=Roles.TEAM
    )
    client.force_login(team_user)

    response = client.get(reverse("written_evaluations:assignments"))
    assert response.status_code == 403


def test_evaluate_foreign_assignment_returns_404(client, season, admin, monkeypatch):
    _, assignments = assign_one(season, admin, monkeypatch)
    other_judge = make_judge()
    client.force_login(other_judge.user)

    response = client.get(reverse("written_evaluations:evaluate", args=[assignments[0].pk]))
    assert response.status_code == 404


# -- List view ------------------------------------------------------------------


def test_assignments_list_shows_own_assignment(client, season, admin, monkeypatch):
    _, assignments = assign_one(season, admin, monkeypatch)
    mine = assignments[0]
    login_as_judge(client, mine)

    response = client.get(reverse("written_evaluations:assignments"))
    assert response.status_code == 200
    content = response.content.decode()
    assert mine.memorandum.team.anonymous_code in content
    assert "In progress" in content


# -- Draft / submit flow --------------------------------------------------------


def test_draft_save_keeps_editable(client, season, admin, monkeypatch):
    _, assignments = assign_one(season, admin, monkeypatch)
    mine = assignments[0]
    login_as_judge(client, mine)

    response = client.post(
        reverse("written_evaluations:evaluate", args=[mine.pk]),
        {"action": "draft", "legal_analysis_score": "8", "comments": "partial notes"},
        follow=True,
    )
    assert response.status_code == 200

    mine.refresh_from_db()
    evaluation = mine.evaluation
    assert evaluation.draft_saved_at is not None
    assert evaluation.submitted_at is None
    assert evaluation.legal_analysis_score == Decimal("8")
    assert mine.status == AssignmentStatus.ASSIGNED

    # Editable on a subsequent GET.
    get_response = client.get(reverse("written_evaluations:evaluate", args=[mine.pk]))
    assert get_response.status_code == 200
    assert "form" in get_response.context
    assert "evaluation" not in get_response.context


def test_submit_computes_total_and_locks(client, season, admin, monkeypatch):
    _, assignments = assign_one(season, admin, monkeypatch)
    mine = assignments[0]
    login_as_judge(client, mine)

    response = client.post(
        reverse("written_evaluations:evaluate", args=[mine.pk]),
        {"action": "submit", "comments": "final", **GOOD_SCORES},
        follow=True,
    )
    assert response.status_code == 200

    mine.refresh_from_db()
    evaluation = mine.evaluation
    assert evaluation.total_score == Decimal("27")
    assert evaluation.submitted_at is not None
    assert mine.status == AssignmentStatus.COMPLETED

    # Subsequent GET is read-only.
    get_response = client.get(reverse("written_evaluations:evaluate", args=[mine.pk]))
    assert get_response.status_code == 200
    assert "evaluation" in get_response.context
    assert "form" not in get_response.context
    content = get_response.content.decode()
    assert "27" in content

    # Subsequent POST is rejected — the submitted evaluation is not changed.
    other_scores = dict(GOOD_SCORES, legal_analysis_score="1")
    post_response = client.post(
        reverse("written_evaluations:evaluate", args=[mine.pk]),
        {"action": "submit", "comments": "tampered", **other_scores},
    )
    assert post_response.status_code == 200
    evaluation.refresh_from_db()
    assert evaluation.total_score == Decimal("27")
    assert evaluation.comments == "final"


def test_anonymity_flag_creates_audit_entry(client, season, admin, monkeypatch):
    _, assignments = assign_one(season, admin, monkeypatch)
    mine = assignments[0]
    login_as_judge(client, mine)

    response = client.post(
        reverse("written_evaluations:evaluate", args=[mine.pk]),
        {
            "action": "submit",
            "comments": "identity revealed in header",
            "anonymity_violation_flag": "on",
            **GOOD_SCORES,
        },
        follow=True,
    )
    assert response.status_code == 200

    mine.refresh_from_db()
    assert mine.evaluation.anonymity_violation_flag is True
    assert AuditLog.objects.filter(
        action="evaluation.anonymity_violation_flagged",
        object_id=str(mine.memorandum.pk),
    ).exists()


# -- Security: anonymity invariant (TZ security invariant #1, §18.3) -----------


def test_team_identity_never_leaks_to_judge_pages(client, season, admin, monkeypatch):
    secret_institution = Institution.get_or_create_by_name("Definitely Secret Law University")
    secret_team_name = "The Confidential Falcons"
    _, assignments = assign_one(
        season,
        admin,
        monkeypatch,
        team_name=secret_team_name,
        institution=secret_institution,
    )
    mine = assignments[0]
    login_as_judge(client, mine)

    list_response = client.get(reverse("written_evaluations:assignments"))
    detail_response = client.get(reverse("written_evaluations:evaluate", args=[mine.pk]))

    for response in (list_response, detail_response):
        assert response.status_code == 200
        content = response.content.decode()
        assert secret_team_name not in content
        assert secret_institution.name not in content

    detail_content = detail_response.content.decode()
    assert mine.memorandum.team.anonymous_code in detail_content
    safe_pdf_url = reverse("evaluation_files:assigned-memorandum", args=[mine.pk])
    assert safe_pdf_url in detail_content

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.competitions.models import DeadlineType, SeasonDeadline
from apps.competitions.services import create_season_with_defaults
from apps.judges.models import ConflictDeclaration, JudgeProfile, JudgeStatus
from apps.memorandums import services as memo_services
from apps.memorandums.models import Side
from apps.teams.models import Team, TeamStatus
from apps.written_evaluations import services
from apps.written_evaluations.models import AssignmentStatus, WrittenAssignment

pytestmark = pytest.mark.django_db

GOOD_SCORES = {
    "legal_analysis_score": "9.5",
    "facts_score": "4",
    "sources_score": "3",
    "structure_score": "4.5",
    "formatting_score": "6",
}


@pytest.fixture
def season():
    season = create_season_with_defaults(name="S26", year=2026, slug="s26")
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
    return User.objects.create_user(email="admin@example.com", password="x", role=Roles.ADMIN)


def make_judge(email, max_written=4) -> JudgeProfile:
    user = User.objects.create_user(email=email, password="x", role=Roles.JUDGE)
    return JudgeProfile.objects.create(
        user=user, status=JudgeStatus.APPROVED, max_written_assignments=max_written
    )


def make_team_with_memo(season, idx, monkeypatch):
    from apps.memorandums import tasks

    monkeypatch.setattr(tasks, "_check_pdf_metadata", lambda f, w: [])
    monkeypatch.setattr(tasks, "_check_docx_metadata", lambda f, w: [])
    code = f"IDL-2026-A{idx:04d}"
    rep = User.objects.create_user(email=f"rep{idx}@e.com", password="x", role=Roles.TEAM)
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


def test_assign_two_judges_each(season, admin, monkeypatch):
    for i in range(3):
        make_team_with_memo(season, i + 1, monkeypatch)
    for i in range(4):
        make_judge(f"judge{i}@e.com")

    report = services.assign_judges(season, actor=admin)
    assert report["assigned"] == 6
    assert not report["skipped"]
    from django.db.models import Count

    per_memo = (
        WrittenAssignment.objects.values("memorandum")
        .annotate(n=Count("id"))
        .values_list("n", flat=True)
    )
    assert set(per_memo) == {2}


def test_assign_respects_conflict(season, admin, monkeypatch):
    team, memorandum = make_team_with_memo(season, 1, monkeypatch)
    conflicted = make_judge("conflicted@e.com")
    clean_a = make_judge("clean-a@e.com")
    clean_b = make_judge("clean-b@e.com")
    ConflictDeclaration.objects.create(
        season=season, judge=conflicted, team=team, has_conflict=True
    )

    services.assign_judges(season, actor=admin)
    judges = set(
        WrittenAssignment.objects.filter(memorandum=memorandum).values_list("judge_id", flat=True)
    )
    assert judges == {clean_a.pk, clean_b.pk}


def test_assign_respects_workload_limit(season, admin, monkeypatch):
    for i in range(2):
        make_team_with_memo(season, i + 1, monkeypatch)
    limited = make_judge("limited@e.com", max_written=1)
    make_judge("free-a@e.com")
    make_judge("free-b@e.com")

    services.assign_judges(season, actor=admin)
    assert (
        WrittenAssignment.objects.filter(judge=limited, status=AssignmentStatus.ASSIGNED).count()
        <= 1
    )


def test_assign_insufficient_judges_skips(season, admin, monkeypatch):
    make_team_with_memo(season, 1, monkeypatch)
    make_judge("only-one@e.com")
    make_judge("second@e.com")
    # ikkinchi jamoa uchun hakamlar yetarli, lekin bitta hakam limiti 1 bo'lsa...
    report = services.assign_judges(season, actor=admin)
    assert report["assigned"] == 2


def test_reassign_keeps_history(season, admin, monkeypatch):
    _, memorandum = make_team_with_memo(season, 1, monkeypatch)
    make_judge("a@e.com")
    make_judge("b@e.com")
    services.assign_judges(season, actor=admin)
    old = WrittenAssignment.objects.filter(memorandum=memorandum).first()
    new_judge = make_judge("c@e.com")

    new = services.reassign(old, new_judge, actor=admin, reason="illness")
    old.refresh_from_db()
    assert old.status == AssignmentStatus.REASSIGNED
    assert new.reassigned_from_id == old.pk
    assert new.judge == new_judge

    with pytest.raises(ValidationError):
        services.reassign(new, new_judge, actor=admin, reason="dup")


def test_scores_validated(season, admin, monkeypatch):
    _, memorandum = make_team_with_memo(season, 1, monkeypatch)
    make_judge("a@e.com")
    make_judge("b@e.com")
    services.assign_judges(season, actor=admin)
    assignment = WrittenAssignment.objects.filter(memorandum=memorandum).first()

    bad = dict(GOOD_SCORES, legal_analysis_score="11")  # max 10
    with pytest.raises(ValidationError, match="between 0 and 10"):
        services.save_evaluation(assignment, bad, "", actor=assignment.judge.user, submit=True)

    bad_step = dict(GOOD_SCORES, facts_score="3.3")  # step 0.5
    with pytest.raises(ValidationError, match="steps of"):
        services.save_evaluation(assignment, bad_step, "", actor=assignment.judge.user, submit=True)


def test_submit_locks_and_reopen_unlocks(season, admin, monkeypatch):
    _, memorandum = make_team_with_memo(season, 1, monkeypatch)
    make_judge("a@e.com")
    make_judge("b@e.com")
    services.assign_judges(season, actor=admin)
    assignment = WrittenAssignment.objects.filter(memorandum=memorandum).first()

    evaluation = services.save_evaluation(
        assignment, GOOD_SCORES, "solid work", actor=assignment.judge.user, submit=True
    )
    assert evaluation.total_score == Decimal("27")
    assignment.refresh_from_db()
    assert assignment.status == AssignmentStatus.COMPLETED

    with pytest.raises(ValidationError, match="cannot be changed"):
        services.save_evaluation(
            assignment, GOOD_SCORES, "edit", actor=assignment.judge.user, submit=True
        )

    services.reopen_evaluation(evaluation, actor=admin, reason="scoring error")
    evaluation.refresh_from_db()
    assert not evaluation.is_submitted
    services.save_evaluation(
        assignment, GOOD_SCORES, "fixed", actor=assignment.judge.user, submit=True
    )


def test_two_judge_average_with_penalty_floor(season, admin, monkeypatch):
    _, memorandum = make_team_with_memo(season, 1, monkeypatch)
    make_judge("a@e.com")
    make_judge("b@e.com")
    services.assign_judges(season, actor=admin)
    assignments = list(WrittenAssignment.objects.filter(memorandum=memorandum))

    result = services.memorandum_written_score(memorandum)
    assert not result["complete"]

    services.save_evaluation(
        assignments[0], GOOD_SCORES, "", actor=assignments[0].judge.user, submit=True
    )  # 27
    low = {
        "legal_analysis_score": "5",
        "facts_score": "2",
        "sources_score": "1",
        "structure_score": "2",
        "formatting_score": "3",
    }  # 13
    services.save_evaluation(assignments[1], low, "", actor=assignments[1].judge.user, submit=True)

    result = services.memorandum_written_score(memorandum)
    assert result["complete"]
    assert result["average"] == Decimal("20")

    memorandum.penalty_points = Decimal("25")
    memorandum.save(update_fields=["penalty_points"])
    result = services.memorandum_written_score(memorandum)
    assert result["final"] == Decimal("0")  # manfiy bo'lmaydi (FR-WEV-006)


def test_assign_judges_is_idempotent_after_evaluations_are_submitted(season, admin, monkeypatch):
    """Regressiya: admin "Hakamlarni taqsimlash" tugmasini ikkinchi marta bosishi.

    Baholar topshirilgach biriktirma COMPLETED bo'ladi. Ilgari hisoblagich faqat
    ASSIGNED ni sanagani uchun memorandum yana "bo'sh" ko'rinardi va o'sha
    hakamlarga qayta biriktirishga urinib, (memorandum, judge) yagonalik
    cheklovini buzardi.
    """
    _, memorandum = make_team_with_memo(season, 1, monkeypatch)
    for i in range(4):
        make_judge(f"idem{i}@e.com")

    first = services.assign_judges(season, actor=admin)
    assert first["assigned"] == 2

    for assignment in memorandum.assignments.all():
        services.save_evaluation(
            assignment, actor=assignment.judge.user, scores=GOOD_SCORES, comments="ok", submit=True
        )
    assert memorandum.assignments.filter(status=AssignmentStatus.COMPLETED).count() == 2

    second = services.assign_judges(season, actor=admin)
    assert second["assigned"] == 0, "bajarilgan memorandum qayta taqsimlanmasligi kerak"
    assert memorandum.assignments.count() == 2


def test_completed_work_counts_towards_judge_workload(season, admin, monkeypatch):
    """`max_written_assignments` — mavsum bo'yicha chegara, ochiq ishlar soni emas."""
    _, first_memo = make_team_with_memo(season, 1, monkeypatch)
    make_team_with_memo(season, 2, monkeypatch)
    make_judge("cap-a@e.com", max_written=1)
    make_judge("cap-b@e.com", max_written=1)

    report = services.assign_judges(season, actor=admin)
    assert report["assigned"] == 2  # ikkala hakam ham limitini to'ldirdi

    for assignment in first_memo.assignments.all():
        services.save_evaluation(
            assignment, actor=assignment.judge.user, scores=GOOD_SCORES, comments="ok", submit=True
        )

    again = services.assign_judges(season, actor=admin)
    assert again["assigned"] == 0
    assert any("eligible judges" in message for message in again["skipped"])

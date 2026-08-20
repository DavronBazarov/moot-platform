from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.cases import services
from apps.cases.models import (
    CaseFile,
    Clarification,
    ClarificationBatch,
    QuestionStatus,
)
from apps.common.tests.helpers import ADMIN_PREFIX, REP_PREFIX, next_phone
from apps.competitions.models import DeadlineType, SeasonDeadline
from apps.competitions.services import create_season_with_defaults
from apps.notifications.models import Notification
from apps.teams.models import Team, TeamStatus

pytestmark = pytest.mark.django_db


@pytest.fixture
def season():
    return create_season_with_defaults(name="S26", year=2026, slug="s26")


@pytest.fixture
def admin():
    return User.objects.create_user(phone=next_phone(ADMIN_PREFIX), password="x", role=Roles.ADMIN)


def approved_team(season, name="Alpha", code="IDL-2026-A0001"):
    rep = User.objects.create_user(phone=next_phone(REP_PREFIX), password="x", role=Roles.TEAM)
    return Team.objects.create(
        season=season,
        name=name,
        representative_user=rep,
        status=TeamStatus.APPROVED,
        anonymous_code=code,
    )


def test_publish_case_file_notifies_teams(season, admin):
    team_a = approved_team(season)
    team_b = approved_team(season, name="Beta", code="IDL-2026-B0002")
    case = CaseFile.objects.create(
        season=season, title="The Case", file=SimpleUploadedFile("case.pdf", b"%PDF")
    )
    services.publish_case_file(case, actor=admin)
    case.refresh_from_db()
    assert case.published_at is not None
    # Email loyihada yo'q — yagona kanal kabinet bildirishnomasi (FR-NOT-002).
    recipients = set(
        Notification.objects.filter(title__icontains="Case published").values_list(
            "user_id", flat=True
        )
    )
    assert recipients == {team_a.representative_user_id, team_b.representative_user_id}


def test_only_approved_team_can_ask(season):
    rep = User.objects.create_user(phone=next_phone(REP_PREFIX), password="x", role=Roles.TEAM)
    draft_team = Team.objects.create(season=season, name="Draft", representative_user=rep)
    with pytest.raises(ValidationError, match="approved"):
        services.submit_question(draft_team, "What is the applicable law?")


def test_question_deadline_enforced(season):
    team = approved_team(season)
    SeasonDeadline.objects.create(
        season=season,
        type=DeadlineType.CLARIFICATION_QUESTIONS,
        ends_at=timezone.now() - timedelta(hours=1),
    )
    with pytest.raises(ValidationError, match="deadline"):
        services.submit_question(team, "Too late question?")


def test_question_within_deadline_ok(season):
    team = approved_team(season)
    SeasonDeadline.objects.create(
        season=season,
        type=DeadlineType.CLARIFICATION_QUESTIONS,
        ends_at=timezone.now() + timedelta(days=1),
    )
    q = services.submit_question(team, "What is the seat of arbitration?")
    assert q.status == QuestionStatus.SUBMITTED


def test_question_status_transitions(season, admin):
    team = approved_team(season)
    q = services.submit_question(team, "Q?")
    services.set_question_status(q, QuestionStatus.UNDER_REVIEW, actor=admin)
    services.set_question_status(q, QuestionStatus.ACCEPTED, actor=admin)
    with pytest.raises(ValidationError):
        services.set_question_status(q, QuestionStatus.REJECTED, actor=admin)


def test_publish_batch_simultaneous(season, admin):
    team_a = approved_team(season)
    team_b = approved_team(season, name="Beta", code="IDL-2026-B0002")
    q = services.submit_question(team_a, "Original question?")
    services.set_question_status(q, QuestionStatus.UNDER_REVIEW, actor=admin)
    services.set_question_status(q, QuestionStatus.ACCEPTED, actor=admin)

    batch = ClarificationBatch.objects.create(season=season, title="Clarifications No. 1")
    Clarification.objects.create(
        season=season,
        batch=batch,
        question=q,
        public_question="What is the applicable law? (anonymized)",
        answer="The law of the fictional state applies.",
        display_order=1,
    )
    Notification.objects.all().delete()
    services.publish_batch(batch, actor=admin)

    batch.refresh_from_db()
    q.refresh_from_db()
    assert batch.status == ClarificationBatch.Status.PUBLISHED
    assert batch.clarifications.first().published_at == batch.published_at
    assert q.status == QuestionStatus.INCLUDED
    # ikkala jamoa ham BIR VAQTDA xabar oladi
    recipients = set(Notification.objects.values_list("user_id", flat=True))
    assert recipients == {
        team_a.representative_user_id,
        team_b.representative_user_id,
    }


def test_publish_empty_batch_blocked(season, admin):
    batch = ClarificationBatch.objects.create(season=season, title="Empty")
    with pytest.raises(ValidationError, match="empty"):
        services.publish_batch(batch, actor=admin)


def test_republish_blocked(season, admin):
    batch = ClarificationBatch.objects.create(
        season=season, title="B1", file=SimpleUploadedFile("c.pdf", b"%PDF")
    )
    services.publish_batch(batch, actor=admin)
    with pytest.raises(ValidationError, match="already"):
        services.publish_batch(batch, actor=admin)

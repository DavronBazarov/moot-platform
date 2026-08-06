"""Admin case/fabula & clarifications management UI tests (TZ FR-CLA-001..005).

`apps.cases.management_urls` is not yet wired into `config/urls.py` (owned by
another agent/integration step — see the docstring in that url module). This
module supplies its own minimal urlconf mirroring config/urls.py, pointing
pytest-django at it via `pytest.mark.urls`, so the admin case-management flow
can be exercised end-to-end through the real view stack without touching
config/urls.py.
"""

from __future__ import annotations

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.accounts.models import Roles, User
from apps.cases import services as case_services
from apps.cases.models import (
    CaseFile,
    Clarification,
    ClarificationBatch,
    QuestionStatus,
)
from apps.competitions.services import create_season_with_defaults
from apps.teams.models import Team, TeamStatus

# Mirrors config/urls.py (owned by another agent/integration step, not yet wired
# with the `apps.cases.management_urls` include below) so full-page GETs render
# base.html/sidebar correctly under test, without this module touching
# config/urls.py itself.

pytestmark = [
    pytest.mark.django_db,
]

PASSWORD = "correct-horse-battery"  # noqa: S105


def _make_user(role: str, email: str) -> User:
    return User.objects.create_user(email=email, password=PASSWORD, role=role)


@pytest.fixture
def season():
    return create_season_with_defaults(name="Season 2026", year=2026, slug="season-2026")


@pytest.fixture
def admin(client) -> User:
    user = _make_user(Roles.ADMIN, "admin@example.com")
    client.force_login(user)
    return user


def approved_team(season, email="rep@example.com", name="Alpha", code="IDL-2026-A0001") -> Team:
    rep = _make_user(Roles.TEAM, email)
    return Team.objects.create(
        season=season,
        name=name,
        representative_user=rep,
        contact_email=email,
        status=TeamStatus.APPROVED,
        anonymous_code=code,
    )


# -- Access control ------------------------------------------------------------------


def test_admin_sees_case_file_list(client, admin, season):
    CaseFile.objects.create(
        season=season, title="The Case", file=SimpleUploadedFile("c.pdf", b"%PDF")
    )

    response = client.get(reverse("cases_mgmt:list"))

    assert response.status_code == 200
    assert "The Case" in response.content.decode()


def test_team_role_forbidden_on_case_file_list(client):
    team_user = _make_user(Roles.TEAM, "team@example.com")
    client.force_login(team_user)

    response = client.get(reverse("cases_mgmt:list"))

    assert response.status_code == 403


def test_team_role_forbidden_on_questions_list(client):
    team_user = _make_user(Roles.TEAM, "team2@example.com")
    client.force_login(team_user)

    response = client.get(reverse("cases_mgmt:questions"))

    assert response.status_code == 403


def test_team_role_forbidden_on_batches_list(client):
    team_user = _make_user(Roles.TEAM, "team3@example.com")
    client.force_login(team_user)

    response = client.get(reverse("cases_mgmt:batches"))

    assert response.status_code == 403


# -- Case file publish -----------------------------------------------------------------


def test_publish_case_file_sets_published_at(client, admin, season):
    approved_team(season)
    case_file = CaseFile.objects.create(
        season=season, title="The Case", file=SimpleUploadedFile("c.pdf", b"%PDF")
    )

    response = client.post(reverse("cases_mgmt:publish", args=[case_file.pk]))

    assert response.status_code == 302
    case_file.refresh_from_db()
    assert case_file.published_at is not None


def test_publish_already_published_case_file_is_a_noop(client, admin, season):
    approved_team(season)
    case_file = CaseFile.objects.create(
        season=season, title="The Case", file=SimpleUploadedFile("c.pdf", b"%PDF")
    )
    case_services.publish_case_file(case_file, actor=admin)
    first_published_at = case_file.published_at

    response = client.post(reverse("cases_mgmt:publish", args=[case_file.pk]))

    assert response.status_code == 302
    case_file.refresh_from_db()
    assert case_file.published_at == first_published_at


# -- Question review flow --------------------------------------------------------------


def test_question_review_flow_submitted_to_accepted(client, admin, season):
    team = approved_team(season)
    question = case_services.submit_question(team, "What is the applicable law?")
    assert question.status == QuestionStatus.SUBMITTED

    response = client.post(
        reverse("cases_mgmt:question-status", args=[question.pk]),
        {"status": QuestionStatus.UNDER_REVIEW, "note": ""},
    )
    assert response.status_code == 302
    question.refresh_from_db()
    assert question.status == QuestionStatus.UNDER_REVIEW

    response = client.post(
        reverse("cases_mgmt:question-status", args=[question.pk]),
        {"status": QuestionStatus.ACCEPTED, "note": "Good question."},
    )
    assert response.status_code == 302
    question.refresh_from_db()
    assert question.status == QuestionStatus.ACCEPTED
    assert question.admin_note == "Good question."


def test_invalid_question_transition_shows_error_and_keeps_status(client, admin, season):
    team = approved_team(season)
    question = case_services.submit_question(team, "What is the seat of arbitration?")

    response = client.post(
        reverse("cases_mgmt:question-status", args=[question.pk]),
        {"status": QuestionStatus.ACCEPTED, "note": ""},
        follow=True,
    )

    assert response.status_code == 200
    question.refresh_from_db()
    assert question.status == QuestionStatus.SUBMITTED
    messages_text = " ".join(str(m) for m in response.context["messages"])
    assert "not allowed" in messages_text.lower()


# -- Batch composer -----------------------------------------------------------------------


def test_batch_composer_add_clarification_and_publish(client, admin, season):
    team = approved_team(season)
    question = case_services.submit_question(team, "What law applies?")
    case_services.set_question_status(question, QuestionStatus.UNDER_REVIEW, actor=admin)
    case_services.set_question_status(question, QuestionStatus.ACCEPTED, actor=admin)

    batch = ClarificationBatch.objects.create(season=season, title="Clarifications No. 1")

    response = client.post(
        reverse("cases_mgmt:clarification-add", args=[batch.pk]),
        {
            "question": str(question.pk),
            "public_question": "What law applies? (anonymized)",
            "answer": "The law of the fictional state applies.",
            "display_order": 1,
        },
    )
    assert response.status_code == 302
    assert batch.clarifications.count() == 1

    response = client.post(reverse("cases_mgmt:batch-publish", args=[batch.pk]))
    assert response.status_code == 302

    batch.refresh_from_db()
    question.refresh_from_db()
    assert batch.status == ClarificationBatch.Status.PUBLISHED
    assert question.status == QuestionStatus.INCLUDED


def test_publish_empty_batch_shows_error_and_stays_draft(client, admin, season):
    batch = ClarificationBatch.objects.create(season=season, title="Empty batch")

    response = client.post(reverse("cases_mgmt:batch-publish", args=[batch.pk]), follow=True)

    assert response.status_code == 200
    batch.refresh_from_db()
    assert batch.status == ClarificationBatch.Status.DRAFT
    messages_text = " ".join(str(m) for m in response.context["messages"])
    assert "empty" in messages_text.lower()


def test_remove_clarification(client, admin, season):
    batch = ClarificationBatch.objects.create(season=season, title="Batch")
    clarification = Clarification.objects.create(
        season=season, batch=batch, public_question="Q?", answer="A.", display_order=1
    )

    response = client.post(reverse("cases_mgmt:clarification-remove", args=[clarification.pk]))

    assert response.status_code == 302
    assert not Clarification.objects.filter(pk=clarification.pk).exists()


def test_cannot_add_clarification_to_published_batch(client, admin, season):
    batch = ClarificationBatch.objects.create(
        season=season, title="B", file=SimpleUploadedFile("c.pdf", b"%PDF")
    )
    case_services.publish_batch(batch, actor=admin)

    response = client.post(
        reverse("cases_mgmt:clarification-add", args=[batch.pk]),
        {"public_question": "Q?", "answer": "A.", "display_order": 1},
    )

    assert response.status_code == 302
    assert batch.clarifications.count() == 0

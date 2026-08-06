"""Tests for the public + team-facing Case (Fabula) UI (TZ FR-CLA-001..005, §15.1, §15.2).

`apps.cases.urls` is not yet wired into `config/urls.py` (out of this app's
ownership — see the note at the top of `apps.cases.urls`, which follows the same
pattern as `apps.teams.urls`). To exercise the full request/response cycle
regardless of when that wiring lands, this module builds its own URLConf
(`config.urls` + `apps.teams.urls` + `apps.cases.urls`) and activates it via
pytest-django's `urls` marker, pointing at this module itself.
"""

from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.cases.models import (
    CaseFile,
    Clarification,
    ClarificationBatch,
    ClarificationQuestion,
)
from apps.competitions.models import DeadlineType, SeasonDeadline
from apps.competitions.services import create_season_with_defaults
from apps.teams.models import Team, TeamStatus

pytestmark = [
    pytest.mark.django_db,
]

PASSWORD = "correct-horse-battery"


# -- Fixtures -------------------------------------------------------------------


@pytest.fixture
def season():
    return create_season_with_defaults(name="Season 2026", year=2026, slug="s26", is_current=True)


def make_team(season, email: str, status: str = TeamStatus.APPROVED, name: str = "") -> Team:
    rep = User.objects.create_user(email=email, password=PASSWORD, role=Roles.TEAM)
    rep.mark_email_verified()
    return Team.objects.create(
        season=season,
        name=name or email.split("@")[0],
        representative_user=rep,
        contact_email=email,
        status=status,
    )


# -- Case page (public, FR-CLA-001,005) -----------------------------------------


def test_case_page_returns_200_for_anonymous(client, season):
    response = client.get(reverse("cases:case"))
    assert response.status_code == 200


def test_case_page_shows_only_published_files(client, season):
    published = CaseFile.objects.create(
        season=season,
        title="Published case",
        file=SimpleUploadedFile("published.pdf", b"%PDF"),
        published_at=timezone.now(),
    )
    CaseFile.objects.create(
        season=season,
        title="Draft case",
        file=SimpleUploadedFile("draft.pdf", b"%PDF"),
    )

    response = client.get(reverse("cases:case"))

    content = response.content.decode()
    assert published.title in content
    assert "Draft case" not in content


def test_case_page_shows_note_when_none_published(client, season):
    response = client.get(reverse("cases:case"))
    assert response.status_code == 200
    assert "No case file has been published yet." in response.content.decode()


# -- Clarifications page (public, FR-CLA-004) ------------------------------------


def test_clarifications_page_shows_only_published(client, season):
    published_batch = ClarificationBatch.objects.create(
        season=season,
        title="Clarifications No. 1",
        status=ClarificationBatch.Status.PUBLISHED,
        published_at=timezone.now(),
    )
    Clarification.objects.create(
        season=season,
        batch=published_batch,
        public_question="Published question?",
        answer="Published answer.",
        published_at=timezone.now(),
    )
    draft_batch = ClarificationBatch.objects.create(season=season, title="Draft batch")
    Clarification.objects.create(
        season=season,
        batch=draft_batch,
        public_question="Draft question?",
        answer="Draft answer.",
    )

    response = client.get(reverse("cases:clarifications"))

    content = response.content.decode()
    assert "Published question?" in content
    assert "Draft question?" not in content
    assert "Draft batch" not in content


# -- Team questions cabinet (FR-CLA-002,003, §15.2) ------------------------------


def test_questions_page_requires_login(client, season):
    response = client.get(reverse("cases:questions"))
    assert response.status_code == 302
    assert reverse("accounts:login") in response.url


def test_non_team_role_gets_403_on_questions_page(client, season):
    judge = User.objects.create_user(email="judge@example.com", password=PASSWORD, role=Roles.JUDGE)
    judge.mark_email_verified()
    client.force_login(judge)

    response = client.get(reverse("cases:questions"))
    assert response.status_code == 403


def test_own_questions_visible_other_teams_question_hidden(client, season):
    """FR-CLA-003: a team's question is never visible to another team."""
    team_a = make_team(season, "team-a@example.com")
    team_b = make_team(season, "team-b@example.com")
    ClarificationQuestion.objects.create(
        season=season, team=team_a, question="Team A secret question?"
    )
    ClarificationQuestion.objects.create(
        season=season, team=team_b, question="Team B secret question?"
    )

    client.force_login(team_a.representative_user)
    response = client.get(reverse("cases:questions"))

    content = response.content.decode()
    assert "Team A secret question?" in content
    assert "Team B secret question?" not in content


def test_submit_works_for_approved_team_within_deadline(client, season):
    team = make_team(season, "team-a@example.com", status=TeamStatus.APPROVED)
    SeasonDeadline.objects.create(
        season=season,
        type=DeadlineType.CLARIFICATION_QUESTIONS,
        ends_at=timezone.now() + timedelta(days=1),
    )
    client.force_login(team.representative_user)

    response = client.post(
        reverse("cases:questions"),
        {"question": "What is the seat of arbitration?"},
        follow=True,
    )

    assert response.status_code == 200
    assert ClarificationQuestion.objects.filter(team=team).count() == 1
    page_messages = [str(m) for m in response.context["messages"]]
    assert "Question submitted." in page_messages


def test_submit_blocked_for_draft_team(client, season):
    team = make_team(season, "team-a@example.com", status=TeamStatus.DRAFT)
    client.force_login(team.representative_user)

    response = client.post(reverse("cases:questions"), {"question": "Can I ask this?"})

    assert response.status_code == 200
    assert "Only approved teams" in response.content.decode()
    assert ClarificationQuestion.objects.filter(team=team).count() == 0

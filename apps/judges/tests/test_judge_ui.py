"""Tests for the judge-facing cabinet UI (TZ FR-JUD-001..004, §15.3).

`apps.judges.urls` is not yet wired into `config/urls.py` (out of this app's
ownership — see the note at the top of `apps.judges.urls`; `apps.judges.file_urls`
is already wired there). To exercise the full request/response cycle regardless
of when that wiring lands, this module builds its own URLConf (`config.urls` +
`apps.judges.urls`) and activates it via pytest-django's `urls` marker, pointing
at this module itself.
"""

import pytest
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import include, path, reverse

from apps.accounts.models import Roles, User
from apps.competitions.models import SeasonStatus
from apps.competitions.services import create_season_with_defaults
from apps.institutions.models import Institution
from apps.judges.models import (
    ConflictDeclaration,
    DeclarationType,
    JudgeDocument,
    JudgeProfile,
    JudgeStatus,
)
from apps.teams.models import Team, TeamStatus
from config.urls import urlpatterns as _project_urlpatterns

urlpatterns = [*_project_urlpatterns, path("", include("apps.judges.urls"))]

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]

PASSWORD = "correct-horse-battery"


# -- Fixtures -------------------------------------------------------------------


@pytest.fixture
def season():
    return create_season_with_defaults(
        name="Season 2026",
        year=2026,
        slug="season-2026",
        is_current=True,
        status=SeasonStatus.REGISTRATION_OPEN,
    )


@pytest.fixture
def judge_user() -> User:
    return User.objects.create_user(email="judge@example.com", password=PASSWORD, role=Roles.JUDGE)


@pytest.fixture
def verified_judge(client, judge_user):
    """A logged-in, email-verified judge with a `JudgeProfile` (as sign-up creates)."""
    judge_user.mark_email_verified()
    JudgeProfile.objects.create(user=judge_user)
    client.force_login(judge_user)
    return judge_user


def add_document(profile: JudgeProfile) -> JudgeDocument:
    return JudgeDocument.objects.create(
        judge=profile,
        file=SimpleUploadedFile("cv.pdf", b"%PDF-1.4 test"),
    )


# -- Sign-up (FR-JUD-001, FR-AUTH-002) -------------------------------------------


def test_signup_creates_judge_user_and_profile_and_sends_verification_email(client):
    response = client.post(
        reverse("judges:signup"),
        {
            "email": "newjudge@example.com",
            "first_name": "Ada",
            "last_name": "Lovelace",
            "password1": "a-very-strong-passw0rd",
            "password2": "a-very-strong-passw0rd",
        },
    )

    assert response.status_code == 200
    assert "judges/signup_done.html" in [t.name for t in response.templates if t.name]

    user = User.objects.get(email="newjudge@example.com")
    assert user.role == Roles.JUDGE
    assert not user.email_verified
    assert user.check_password("a-very-strong-passw0rd")
    assert JudgeProfile.objects.filter(user=user).exists()

    assert len(mail.outbox) == 1
    assert user.email in mail.outbox[0].to


# -- Access control ---------------------------------------------------------


def test_dashboard_requires_login(client):
    response = client.get(reverse("judges:dashboard"))
    assert response.status_code == 302
    assert reverse("accounts:login") in response.url


def test_team_user_gets_403_on_judge_dashboard(client):
    team_user = User.objects.create_user(
        email="rep@example.com", password=PASSWORD, role=Roles.TEAM
    )
    team_user.mark_email_verified()
    client.force_login(team_user)

    response = client.get(reverse("judges:dashboard"))
    assert response.status_code == 403


def test_unverified_judge_sees_verify_required_page(client, judge_user):
    JudgeProfile.objects.create(user=judge_user)
    client.force_login(judge_user)

    response = client.get(reverse("judges:dashboard"))
    assert response.status_code == 403
    assert "judges/verify_required.html" in [t.name for t in response.templates if t.name]


# -- Documents ----------------------------------------------------------------


def test_document_upload_works(client, verified_judge):
    profile = JudgeProfile.objects.get(user=verified_judge)

    response = client.post(
        reverse("judges:documents"),
        {
            "document_type": "cv",
            "file": SimpleUploadedFile("cv.pdf", b"%PDF-1.4 test", content_type="application/pdf"),
        },
    )

    assert response.status_code == 302
    assert response.url == reverse("judges:documents")
    assert profile.documents.count() == 1
    document = profile.documents.get()
    assert document.document_type == "cv"


# -- Submit (FR-JUD-001) ---------------------------------------------------------


def test_submit_without_document_shows_error(client, season, verified_judge):
    response = client.post(reverse("judges:submit"), follow=True)

    assert response.status_code == 200
    messages = [str(m) for m in response.context["messages"]]
    assert any("document" in message for message in messages)

    profile = JudgeProfile.objects.get(user=verified_judge)
    assert profile.status == JudgeStatus.DRAFT


def test_submit_with_document_succeeds(client, season, verified_judge):
    profile = JudgeProfile.objects.get(user=verified_judge)
    add_document(profile)

    response = client.post(reverse("judges:submit"), follow=True)

    assert response.status_code == 200
    messages = [str(m) for m in response.context["messages"]]
    assert "Application submitted." in messages

    profile.refresh_from_db()
    assert profile.status == JudgeStatus.SUBMITTED
    assert profile.submitted_at is not None


# -- Conflict declarations (FR-JUD-004) ------------------------------------------


def test_conflict_declaration_create_and_confirm(client, season, verified_judge):
    profile = JudgeProfile.objects.get(user=verified_judge)
    institution = Institution.get_or_create_by_name("TSUL")

    response = client.post(
        reverse("judges:conflicts"),
        {
            "declaration_type": DeclarationType.INSTITUTION,
            "team": "",
            "institution": str(institution.pk),
            "has_conflict": "on",
            "details": "Former employer.",
        },
    )
    assert response.status_code == 302

    declaration = ConflictDeclaration.objects.get(judge=profile, institution=institution)
    assert declaration.has_conflict is True
    assert declaration.confirmed_at is None

    response = client.post(reverse("judges:conflict-confirm", args=[declaration.pk]), follow=True)
    assert response.status_code == 200
    messages = [str(m) for m in response.context["messages"]]
    assert "Declaration confirmed." in messages

    declaration.refresh_from_db()
    assert declaration.confirmed_at is not None


def test_conflict_team_choices_show_anonymous_code_not_team_name(client, season, verified_judge):
    rep = User.objects.create_user(email="rep@example.com", password=PASSWORD, role=Roles.TEAM)
    team = Team.objects.create(
        season=season,
        name="Very Secret Team Name",
        representative_user=rep,
        contact_email="rep@example.com",
        status=TeamStatus.APPROVED,
        anonymous_code="IDL-2026-A0001",
    )

    response = client.get(reverse("judges:conflicts"))

    assert response.status_code == 200
    content = response.content.decode()
    assert "IDL-2026-A0001" in content
    assert team.name not in content

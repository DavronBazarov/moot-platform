"""Admin judge-review UI tests (TZ FR-JUD-002..004, §12.5).

`apps.judges.management_urls` / `apps.judges.file_urls` are not yet wired into
`config/urls.py` (that file is owned by another agent/integration step — see
the docstring in `apps.judges.management_urls`). This module supplies its own
minimal urlconf and points pytest-django at it via `pytest.mark.urls`, so the
admin review flow can be exercised end-to-end through the real view stack
without touching `config/urls.py`. Mirrors
`apps.teams.tests.test_management_review`.
"""

from __future__ import annotations

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import include, path, reverse

from apps.accounts.models import Roles, User
from apps.audit.models import AuditLog
from apps.content.views import HomeView
from apps.judges import services as judge_services
from apps.judges.models import JudgeDocument, JudgeProfile, JudgeStatus

# Mirrors config/urls.py (owned by another agent/integration step, not yet wired
# with the two new `include()`s below) so full-page GETs render base.html/sidebar
# correctly under test, without this module touching config/urls.py itself.
urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("accounts/", include("apps.accounts.urls")),
    path("", include("apps.competitions.urls")),
    path("", include("apps.content.urls")),
    path("", include("apps.common.urls")),
    path("", include("apps.content.management_urls")),
    path("", include("apps.teams.management_urls")),
    path("", include("apps.institutions.management_urls")),
    path("", include("apps.judges.file_urls")),
    path("", include("apps.judges.management_urls")),
]

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]

PASSWORD = "correct-horse-battery"


def _make_user(role: str, email: str) -> User:
    return User.objects.create_user(email=email, password=PASSWORD, role=role)


@pytest.fixture
def admin(client) -> User:
    user = _make_user(Roles.ADMIN, "admin@example.com")
    client.force_login(user)
    return user


def make_submitted_judge(email: str = "judge@example.com") -> JudgeProfile:
    """Draft judge profile with a CV document, submitted (FR-JUD-002)."""
    user = _make_user(Roles.JUDGE, email)
    profile = JudgeProfile.objects.create(user=user, organization="Law Firm", country="Uzbekistan")
    JudgeDocument.objects.create(
        judge=profile,
        document_type=JudgeDocument.DocumentType.CV,
        file=SimpleUploadedFile("cv.pdf", b"%PDF-1.4 test"),
    )
    judge_services.submit_application(profile, actor=user)
    return profile


# -- Access control --------------------------------------------------------------


def test_admin_sees_judge_list(client, admin):
    make_submitted_judge()

    response = client.get(reverse("judges_mgmt:list"))

    assert response.status_code == 200
    assert "judge@example.com" in response.content.decode()


def test_team_role_forbidden_on_list(client):
    team_user = _make_user(Roles.TEAM, "team@example.com")
    client.force_login(team_user)

    response = client.get(reverse("judges_mgmt:list"))

    assert response.status_code == 403


def test_team_role_forbidden_on_detail(client):
    profile = make_submitted_judge()
    other = _make_user(Roles.TEAM, "other@example.com")
    client.force_login(other)

    response = client.get(reverse("judges_mgmt:detail", args=[profile.pk]))

    assert response.status_code == 403


# -- Full review flow -------------------------------------------------------------


def test_full_review_flow_start_review_then_approve(client, admin):
    profile = make_submitted_judge()
    assert profile.status == JudgeStatus.SUBMITTED

    response = client.post(reverse("judges_mgmt:start-review", args=[profile.pk]))
    assert response.status_code == 302
    profile.refresh_from_db()
    assert profile.status == JudgeStatus.UNDER_REVIEW

    response = client.post(reverse("judges_mgmt:approve", args=[profile.pk]))
    assert response.status_code == 302
    profile.refresh_from_db()
    assert profile.status == JudgeStatus.APPROVED
    assert profile.approved_by_id == admin.pk


def test_invalid_transition_shows_error(client, admin):
    profile = make_submitted_judge()

    # Approve is not allowed straight from "submitted" (must go through review first).
    response = client.post(reverse("judges_mgmt:approve", args=[profile.pk]))

    assert response.status_code == 302
    profile.refresh_from_db()
    assert profile.status == JudgeStatus.SUBMITTED


def test_reject_stores_reason(client, admin):
    profile = make_submitted_judge()
    judge_services.start_review(profile, actor=admin)

    response = client.post(
        reverse("judges_mgmt:reject", args=[profile.pk]),
        {"reason": "Insufficient experience."},
    )

    assert response.status_code == 302
    profile.refresh_from_db()
    assert profile.status == JudgeStatus.REJECTED
    assert profile.rejection_reason == "Insufficient experience."


def test_suspend_and_reinstate(client, admin):
    profile = make_submitted_judge()
    judge_services.start_review(profile, actor=admin)
    judge_services.approve_judge(profile, actor=admin)

    response = client.post(
        reverse("judges_mgmt:suspend", args=[profile.pk]),
        {"reason": "Conflict of interest found."},
    )
    assert response.status_code == 302
    profile.refresh_from_db()
    assert profile.status == JudgeStatus.SUSPENDED

    response = client.post(reverse("judges_mgmt:reinstate", args=[profile.pk]))
    assert response.status_code == 302
    profile.refresh_from_db()
    assert profile.status == JudgeStatus.APPROVED


# -- Workload ------------------------------------------------------------------


def test_workload_update(client, admin):
    profile = make_submitted_judge()

    response = client.post(
        reverse("judges_mgmt:workload", args=[profile.pk]),
        {"max_written_assignments": 6, "max_oral_rounds": 2},
    )

    assert response.status_code == 302
    profile.refresh_from_db()
    assert profile.max_written_assignments == 6
    assert profile.max_oral_rounds == 2


def test_workload_update_out_of_range_rejected(client, admin):
    profile = make_submitted_judge()
    original = profile.max_written_assignments

    response = client.post(
        reverse("judges_mgmt:workload", args=[profile.pk]),
        {"max_written_assignments": 51, "max_oral_rounds": 2},
    )

    assert response.status_code == 302
    profile.refresh_from_db()
    assert profile.max_written_assignments == original


# -- Document verification ----------------------------------------------------------


def test_document_verify_flips_status_and_audits(client, admin):
    profile = make_submitted_judge()
    document = profile.documents.get()
    assert document.verification_status == JudgeDocument.VerificationStatus.PENDING

    response = client.post(
        reverse("judges_mgmt:document-decide", args=[document.pk]),
        {"decision": "verified"},
    )

    assert response.status_code == 302
    document.refresh_from_db()
    assert document.verification_status == JudgeDocument.VerificationStatus.VERIFIED
    assert AuditLog.objects.filter(
        action="judge.document_verified", object_id=str(document.pk)
    ).exists()


def test_document_reject_flips_status(client, admin):
    profile = make_submitted_judge()
    document = profile.documents.get()

    response = client.post(
        reverse("judges_mgmt:document-decide", args=[document.pk]),
        {"decision": "rejected"},
    )

    assert response.status_code == 302
    document.refresh_from_db()
    assert document.verification_status == JudgeDocument.VerificationStatus.REJECTED


# -- Detail page & conflicts overview -----------------------------------------------


def test_detail_page_renders(client, admin):
    profile = make_submitted_judge()

    response = client.get(reverse("judges_mgmt:detail", args=[profile.pk]))

    assert response.status_code == 200
    assert "judge@example.com" in response.content.decode()


def test_conflicts_overview_renders(client, admin):
    response = client.get(reverse("judges_mgmt:conflicts"))

    assert response.status_code == 200

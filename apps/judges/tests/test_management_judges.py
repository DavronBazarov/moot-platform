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
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.audit.models import AuditLog
from apps.common.tests.helpers import email_for_role
from apps.judges import services as judge_services
from apps.judges.models import JudgeDocument, JudgeProfile, JudgeStatus

# Mirrors config/urls.py (owned by another agent/integration step, not yet wired
# with the two new `include()`s below) so full-page GETs render base.html/sidebar
# correctly under test, without this module touching config/urls.py itself.

pytestmark = [
    pytest.mark.django_db,
]

PASSWORD = "correct-horse-battery"


def _make_user(role: str) -> User:
    # Manzil TASDIQLANGAN: tasdiqlanmagan hisob ariza topshira olmaydi
    # (FR-AUTH-002, `apps.accounts.services.require_verified_email`).
    return User.objects.create_user(
        email=email_for_role(role),
        password=PASSWORD,
        role=role,
        email_verified_at=timezone.now(),
    )


@pytest.fixture
def admin(client) -> User:
    user = _make_user(Roles.ADMIN)
    client.force_login(user)
    return user


def make_submitted_judge() -> JudgeProfile:
    """Draft judge profile with a CV document, submitted (FR-JUD-002)."""
    user = _make_user(Roles.JUDGE)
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
    profile = make_submitted_judge()

    response = client.get(reverse("judges_mgmt:list"))

    assert response.status_code == 200
    # Ro'yxatda hakam endi telefon raqami bilan emas, email bilan tanaladi.
    assert profile.user.email in response.content.decode()


def test_judge_list_search_finds_a_judge_by_name(client, admin):
    """Ism ro'yxatning birinchi ustuni — qidiruv uni topa olishi shart."""
    wanted = make_submitted_judge()
    wanted.user.first_name, wanted.user.last_name = "Kamola", "Rasulova"
    wanted.user.save(update_fields=["first_name", "last_name"])
    other = make_submitted_judge()
    other.user.first_name, other.user.last_name = "Rustam", "Aliyev"
    other.user.save(update_fields=["first_name", "last_name"])

    for query in ("Kamola", "kamola", "Rasulova"):
        body = client.get(reverse("judges_mgmt:list"), {"q": query}).content.decode()
        assert wanted.user.email in body, query
        assert other.user.email not in body, query


def test_judge_list_search_finds_a_judge_by_email(client, admin):
    wanted = make_submitted_judge()
    other = make_submitted_judge()

    body = client.get(reverse("judges_mgmt:list"), {"q": wanted.user.email}).content.decode()

    assert wanted.user.email in body
    assert other.user.email not in body


def test_judge_list_links_the_name_to_the_detail_page(client, admin):
    """Ism ham, email ham kartochkaga olib boradi."""
    profile = make_submitted_judge()
    profile.user.first_name, profile.user.last_name = "Kamola", "Rasulova"
    profile.user.save(update_fields=["first_name", "last_name"])
    detail_url = reverse("judges_mgmt:detail", args=[profile.pk])

    body = client.get(reverse("judges_mgmt:list")).content.decode()

    assert f">{profile.user.email}</a>" in body
    assert ">Kamola Rasulova</a>" in body
    assert body.count(detail_url) >= 2
    # `{# … #}` bir qatordan oshsa Django uni izoh emas, matn deb chiqaradi.
    assert "{#" not in body


def test_team_role_forbidden_on_list(client):
    team_user = _make_user(Roles.TEAM)
    client.force_login(team_user)

    response = client.get(reverse("judges_mgmt:list"))

    assert response.status_code == 403


def test_team_role_forbidden_on_detail(client):
    profile = make_submitted_judge()
    other = _make_user(Roles.TEAM)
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
    assert profile.user.email in response.content.decode()


def test_conflicts_overview_renders(client, admin):
    response = client.get(reverse("judges_mgmt:conflicts"))

    assert response.status_code == 200

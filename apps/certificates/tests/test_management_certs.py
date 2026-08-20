"""Admin certificate management UI + bulk task tests (TZ FR-CER-001..005, §22).

Uses the real `config.urls` (ROOT_URLCONF) — no `pytest.mark.urls` override.
`apps.certificates.management_urls` is not yet wired into `config/urls.py`
(integration step, out of this task's file ownership — see the docstring in
`apps/certificates/management_urls.py`). Until
`path("", include("apps.certificates.management_urls"))` is added there, the
`certs_mgmt:*` names won't resolve and the view tests below will fail with
`NoReverseMatch`; that is expected until the integration step runs (mirrors
`apps/oral_rounds/tests/test_management_rounds.py`). The bulk-task tests call
`apps.certificates.tasks.bulk_generate_certificates` directly and don't
depend on that wiring — `CELERY_TASK_ALWAYS_EAGER=True` in
`config.settings.test` makes `.delay(...)` run synchronously either way.
"""

from __future__ import annotations

import pytest
from django.urls import reverse

from apps.accounts.models import Roles, User
from apps.certificates import services
from apps.certificates.models import Certificate, CertificateType
from apps.certificates.tasks import bulk_generate_certificates
from apps.common.tests.helpers import (
    ADMIN_PREFIX,
    JUDGE_PREFIX,
    REP_PREFIX,
    member_phone,
    next_phone,
)
from apps.competitions.services import create_season_with_defaults
from apps.judges.models import JudgeProfile, JudgeStatus
from apps.teams.models import Coach, Team, TeamMember, TeamStatus

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"  # noqa: S105 — test fixture, not a real secret


@pytest.fixture
def season():
    return create_season_with_defaults(name="S26-Certs", year=2026, slug="s26-certs")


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


# -- Access control ------------------------------------------------------------------


def test_team_role_forbidden(client, season):
    team_user = User.objects.create_user(
        phone=next_phone(REP_PREFIX), password=PASSWORD, role=Roles.TEAM
    )
    client.force_login(team_user)

    response = client.get(reverse("certs_mgmt:list"))

    assert response.status_code == 403


# -- Individual generate + revoke (FR-CER-002,003,005) -------------------------------


def test_generate_view_creates_pdf_row(client, admin, season):
    response = client.post(
        reverse("certs_mgmt:generate"),
        {
            "season": str(season.pk),
            "recipient_type": CertificateType.PARTICIPANT,
            "recipient_name": "Aziz Karimov",
            "recipient_reference": "",
            "team_or_institution": "IDL-2026-A0001",
            "award_title": "",
            "template": "",
        },
        follow=True,
    )

    assert response.status_code == 200
    certificate = Certificate.objects.get(season=season, recipient_name="Aziz Karimov")
    assert certificate.issued_by_id == admin.pk
    with certificate.pdf_file.open("rb") as fh:
        assert fh.read(5) == b"%PDF-"


def test_revoke_view(client, admin, season):
    certificate = services.generate_certificate(
        season=season,
        recipient_type=CertificateType.JUDGE,
        recipient_name="Judge Doe",
        actor=admin,
    )

    response = client.post(
        reverse("certs_mgmt:revoke", args=[certificate.pk]),
        {"reason": "Issued in error."},
        follow=True,
    )

    assert response.status_code == 200
    certificate.refresh_from_db()
    assert not certificate.is_valid
    assert certificate.revoke_reason == "Issued in error."


# -- Bulk generate view: queues the task (FR-CER-002, §22) ---------------------------


def test_bulk_generate_view_starts_background_task(client, admin, season):
    team = make_team(season, 1)
    TeamMember.objects.create(
        team=team, first_name="Aziz", last_name="Karimov", phone=member_phone()
    )

    response = client.post(
        reverse("certs_mgmt:bulk-generate"), {"season": str(season.pk)}, follow=True
    )

    assert response.status_code == 200
    page_messages = " ".join(str(m) for m in response.context["messages"])
    assert "background" in page_messages.lower()
    assert Certificate.objects.filter(season=season, recipient_name="Aziz Karimov").exists()


# -- Bulk task: eligible people + dedup on second run (FR-CER-002) -------------------


def test_bulk_generate_certificates_task(admin, season):
    team = make_team(season, 1)
    TeamMember.objects.create(
        team=team, first_name="Aziz", last_name="Karimov", phone=member_phone()
    )
    TeamMember.objects.create(
        team=team, first_name="Malika", last_name="Yusupova", phone=member_phone()
    )
    Coach.objects.create(team=team, first_name="Coach", last_name="Rustamov")
    judge_user = User.objects.create_user(
        phone=next_phone(JUDGE_PREFIX), password=PASSWORD, role=Roles.JUDGE
    )
    JudgeProfile.objects.create(user=judge_user, status=JudgeStatus.APPROVED)

    first_run = bulk_generate_certificates.delay(
        season_id=str(season.pk), actor_id=str(admin.pk)
    ).get()

    # 2 participants + 1 coach + 1 judge = 4 new certificates.
    assert first_run == {"created": 4, "skipped": 0}
    assert Certificate.objects.filter(season=season).count() == 4

    second_run = bulk_generate_certificates.delay(
        season_id=str(season.pk), actor_id=str(admin.pk)
    ).get()

    # Everyone already has a non-revoked cert of the same type+name+season.
    assert second_run == {"created": 0, "skipped": 4}
    assert Certificate.objects.filter(season=season).count() == 4


def test_bulk_generate_reissues_after_revoke(admin, season):
    team = make_team(season, 1)
    TeamMember.objects.create(
        team=team, first_name="Aziz", last_name="Karimov", phone=member_phone()
    )

    bulk_generate_certificates.delay(season_id=str(season.pk), actor_id=str(admin.pk)).get()
    certificate = Certificate.objects.get(season=season, recipient_name="Aziz Karimov")
    services.revoke_certificate(certificate, actor=admin, reason="duplicate")

    result = bulk_generate_certificates.delay(
        season_id=str(season.pk), actor_id=str(admin.pk)
    ).get()

    # A revoked certificate no longer blocks re-issuance.
    assert result == {"created": 1, "skipped": 0}
    assert Certificate.objects.filter(season=season, recipient_name="Aziz Karimov").count() == 2


# -- Template preview: renders posted (unsaved) HTML straight to PDF ----------------


def test_template_preview_returns_pdf(client, admin):
    response = client.post(
        reverse("certs_mgmt:template-preview"),
        {"html_template": "<html><body>{{ recipient_name }}</body></html>"},
    )

    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert response.content[:5] == b"%PDF-"

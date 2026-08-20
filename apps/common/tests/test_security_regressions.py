"""Xavfsizlik auditidan keyingi regressiya testlari (Opus audit: C1, H1, M1, L4)."""

from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.certificates import services as cert_services
from apps.certificates.models import CertificateType
from apps.common.tests.helpers import ADMIN_PREFIX, JUDGE_PREFIX, REP_PREFIX, next_phone
from apps.competitions.models import DeadlineType, SeasonDeadline
from apps.competitions.services import create_season_with_defaults
from apps.judges.models import JudgeProfile, JudgeStatus
from apps.memorandums import services as memo_services
from apps.memorandums.models import AnonymityStatus, Side
from apps.oral_rounds import services as round_services
from apps.oral_rounds.models import RoundStage
from apps.teams.models import Team, TeamStatus
from apps.written_evaluations import services as wev_services
from apps.written_evaluations.models import WrittenAssignment

pytestmark = pytest.mark.django_db


@pytest.fixture
def season():
    season = create_season_with_defaults(name="S26", year=2026, slug="s26")
    for dtype in (DeadlineType.CLAIMANT_MEMORANDUM, DeadlineType.WRITTEN_EVALUATION):
        SeasonDeadline.objects.create(
            season=season, type=dtype, ends_at=timezone.now() + timedelta(days=7)
        )
    return season


@pytest.fixture
def admin():
    return User.objects.create_user(phone=next_phone(ADMIN_PREFIX), password="x", role=Roles.ADMIN)


def make_team(season, idx=1):
    rep = User.objects.create_user(phone=next_phone(REP_PREFIX), password="x", role=Roles.TEAM)
    return Team.objects.create(
        season=season,
        name=f"Confidential Team {idx}",
        representative_user=rep,
        status=TeamStatus.APPROVED,
        anonymous_code=f"IDL-2026-A{idx:04d}",
    )


def upload(team, monkeypatch, flagged=False):
    from apps.memorandums import tasks

    issues = ["metadata reveals team"] if flagged else []
    monkeypatch.setattr(tasks, "_check_pdf_metadata", lambda f, w: issues)
    monkeypatch.setattr(tasks, "_check_docx_metadata", lambda f, w: [])
    memorandum = memo_services.get_or_create_memorandum(team, Side.CLAIMANT)
    memo_services.upload_version(
        memorandum,
        SimpleUploadedFile(f"{team.anonymous_code}.pdf", b"%PDF"),
        SimpleUploadedFile(f"{team.anonymous_code}.docx", b"PK"),
        actor=team.representative_user,
    )
    memorandum.refresh_from_db()
    return memorandum


# -- C1: sertifikat seriya raqami bilan yuklab olib bo'lmaydi --------------------


def test_c1_certificate_download_rejects_serial_number(client, season, admin):
    certificate = cert_services.generate_certificate(
        season=season,
        recipient_type=CertificateType.PARTICIPANT,
        recipient_name="Real Person Name",
        team_or_institution="IDL-2026-A0001",
        actor=admin,
    )
    # Seriya raqami ketma-ket va taxmin qilinadi — u bilan PDF berilmaydi
    by_serial = client.get(reverse("certificates:download", args=[certificate.serial_number]))
    assert by_serial.status_code == 404
    # Faqat QR/verification kodi ishlaydi
    by_code = client.get(reverse("certificates:download", args=[certificate.verification_code]))
    assert by_code.status_code == 200


# -- H1: anonimlik buzilgan memorandum hakamga berilmaydi ----------------------


def test_h1_flagged_memorandum_not_assigned(season, admin, monkeypatch):
    team = make_team(season)
    memorandum = upload(team, monkeypatch, flagged=True)
    assert memorandum.anonymity_status == AnonymityStatus.FLAGGED
    JudgeProfile.objects.create(
        user=User.objects.create_user(
            phone=next_phone(JUDGE_PREFIX), password="x", role=Roles.JUDGE
        ),
        status=JudgeStatus.APPROVED,
    )
    JudgeProfile.objects.create(
        user=User.objects.create_user(
            phone=next_phone(JUDGE_PREFIX), password="x", role=Roles.JUDGE
        ),
        status=JudgeStatus.APPROVED,
    )
    report = wev_services.assign_judges(season, actor=admin)
    assert report["assigned"] == 0
    assert any("anonymity check not passed" in s for s in report["skipped"])


def test_h1_flagged_memorandum_pdf_blocked_for_judge(client, season, admin, monkeypatch):
    team = make_team(season)
    memorandum = upload(team, monkeypatch, flagged=False)
    for _i in (1, 2):
        JudgeProfile.objects.create(
            user=User.objects.create_user(
                phone=next_phone(JUDGE_PREFIX), password="x", role=Roles.JUDGE
            ),
            status=JudgeStatus.APPROVED,
        )
    wev_services.assign_judges(season, actor=admin)
    assignment = WrittenAssignment.objects.first()
    client.force_login(assignment.judge.user)
    url = reverse("evaluation_files:assigned-memorandum", args=[assignment.pk])
    assert client.get(url).status_code == 200

    # Admin keyinchalik anonimlik buzilganini belgilasa — fayl darhol yopiladi
    memo_services.set_anonymity_status(
        memorandum, AnonymityStatus.FLAGGED, actor=admin, reason="judge reported"
    )
    assert client.get(url).status_code == 403


# -- M1: Team.__str__ shifrni qaytaradi ----------------------------------------


def test_m1_team_str_is_anonymous_code(season):
    team = make_team(season)
    assert str(team) == team.anonymous_code
    assert "Confidential" not in str(team)


# -- L4: operator token muddati majburiy ---------------------------------------


def test_l4_token_without_expiry_rejected(season, admin):
    make_team(season, 1)
    make_team(season, 2)
    stage = RoundStage.objects.create(season=season, name="Q", order=1, judge_count=3)
    round_services.generate_qualifying_pairings(stage, actor=admin)
    oral_round = stage.rounds.first()
    raw = round_services.issue_operator_token(oral_round, actor=admin)
    assert round_services.verify_operator_token(oral_round, raw)

    oral_round.operator_token_expires_at = None
    oral_round.save(update_fields=["operator_token_expires_at"])
    assert not round_services.verify_operator_token(oral_round, raw)


# -- E1: loyihada email kanali umuman yo'q --------------------------------------


MAIL_MARKERS = ("send_mail(", "django.core.mail", "EmailMessage(", "get_connection(")
SCANNED_ROOTS = ("apps", "config")


def test_no_mail_is_sent_anywhere():
    """Email is gone from the project (`docs/tz-chetlashish.md`).

    `Notification` is the only channel left, so a stray `send_mail()` would go
    nowhere: there is no SMTP configuration any more and the message would be
    lost without a trace. Silent data loss is exactly what a regression test is
    for, so this scans the source instead of a single call site — and it also
    stops the deleted infrastructure from creeping back in one import at a time.
    """
    from pathlib import Path

    from django.conf import settings

    offenders = []
    for root in SCANNED_ROOTS:
        for path in (Path(settings.BASE_DIR) / root).rglob("*.py"):
            if path.name == Path(__file__).name:
                continue
            text = path.read_text(encoding="utf-8")
            for marker in MAIL_MARKERS:
                if marker in text:
                    offenders.append(f"{path.relative_to(settings.BASE_DIR)}: {marker}")

    assert not offenders, "mail sending is not allowed any more: " + ", ".join(offenders)


def test_settings_modules_declare_no_email_configuration():
    """`settings.EMAIL_HOST` cannot be asserted on: Django's own global defaults
    always define it. What must stay gone is the project *declaring* it — an
    `EMAIL_BACKEND` line is how a deleted mail channel quietly comes back."""
    from pathlib import Path

    from django.conf import settings

    offenders = []
    for path in (Path(settings.BASE_DIR) / "config" / "settings").glob("*.py"):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.startswith(("EMAIL_", "DEFAULT_FROM_EMAIL", "SERVER_EMAIL")):
                offenders.append(f"{path.name}:{number}")

    assert not offenders, "email settings must not come back: " + ", ".join(offenders)

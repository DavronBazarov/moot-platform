"""Xavfsizlik auditidan keyingi regressiya testlari (Opus audit: C1, H1, M1, L4)."""

from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.certificates import services as cert_services
from apps.certificates.models import CertificateType
from apps.common.tests.helpers import ADMIN_ROLE, JUDGE_ROLE, REP_ROLE, next_email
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
    return User.objects.create_user(email=next_email(ADMIN_ROLE), password="x", role=Roles.ADMIN)


def make_team(season, idx=1):
    rep = User.objects.create_user(email=next_email(REP_ROLE), password="x", role=Roles.TEAM)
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
        user=User.objects.create_user(email=next_email(JUDGE_ROLE), password="x", role=Roles.JUDGE),
        status=JudgeStatus.APPROVED,
    )
    JudgeProfile.objects.create(
        user=User.objects.create_user(email=next_email(JUDGE_ROLE), password="x", role=Roles.JUDGE),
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
                email=next_email(JUDGE_ROLE), password="x", role=Roles.JUDGE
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


# Chiquvchi pochta loyihaga qaytdi (TZ FR-AUTH-002/003, FR-NOT-001), lekin
# BITTA eshik orqali. Quyidagi ikki test o'sha eshikni qo'riqlaydi.
MAIL_MARKERS = ("send_mail(", "django.core.mail", "EmailMessage(", "get_connection(")
SCANNED_ROOTS = ("apps", "config")
# Yagona ruxsat etilgan modul. `django.contrib.auth` ning o'z parol tiklash
# formasi ham pochta yuboradi, lekin biz uning `send_mail()` ini bekor qilib
# navbatga yo'naltiramiz — ya'ni loyihaning o'z kodida chaqiruv shu yerda.
MAIL_MODULE = "apps/notifications/email.py"
# `config/settings/*.py` da `django.core.mail.backends…` — bu IMPORT emas,
# backend yo'lining satri. Uni `test_settings_declare_a_mail_backend_per_environment`
# alohida tekshiradi, shuning uchun bu skan sozlamalarga qaramaydi.
SETTINGS_PREFIX = "config/settings/"


def test_django_mail_is_imported_in_exactly_one_module():
    """Pochta loyihadan BITTA eshik orqali chiqadi.

    `django.core.mail` boshqa joyda ishlatilsa, o'sha xat `EmailLog` ni ham,
    qayta urinish siyosatini ham, qabul qiluvchining tilini ham chetlab
    o'tadi: yuboriladi, lekin hech qayerda qayd bo'lmaydi va yiqilsa hech kim
    bilmaydi. Aynan shu jimgina yo'qolish uchun regressiya testi yoziladi.
    """
    from pathlib import Path

    from django.conf import settings

    offenders = []
    for root in SCANNED_ROOTS:
        for path in (Path(settings.BASE_DIR) / root).rglob("*.py"):
            relative = str(path.relative_to(settings.BASE_DIR))
            if (
                path.name == Path(__file__).name
                or relative == MAIL_MODULE
                or relative.startswith(SETTINGS_PREFIX)
            ):
                continue
            text = path.read_text(encoding="utf-8")
            for marker in MAIL_MARKERS:
                if marker in text:
                    offenders.append(f"{relative}: {marker}")

    assert not offenders, (
        f"mail may only leave through {MAIL_MODULE}, but also found: " + ", ".join(offenders)
    )


def test_email_log_never_stores_a_message_body():
    """TZ §21: jurnalda parol ham, token ham turmaydi.

    Tasdiqlash va parol tiklash xatlarida TIRIK token bo'ladi, `EmailLog` esa
    `/management/emails/` da administratorga ochiq. Shuning uchun matn ustun
    sifatida UMUMAN yo'q: jurnalda faqat shablon nomi va maxfiy bo'lmagan
    kontekst turadi, matn esa yuborish paytida qayta render qilinadi.

    Buni kod ko'rigi emas, modelning o'zi kafolatlashi kerak — shuning uchun
    maydonlar ro'yxati aynan tekshiriladi.
    """
    from apps.notifications.models import EmailLog

    field_names = {field.name for field in EmailLog._meta.get_fields()}
    assert "body" not in field_names
    assert "message" not in field_names
    assert "html" not in field_names


def test_settings_declare_a_mail_backend_per_environment():
    """`EMAIL_BACKEND` har muhitda ALOHIDA e'lon qilinadi.

    `base.py` da atayin yo'q: noto'g'ri muhitda jimgina haqiqiy SMTP'ga
    urinib ketmasin. Test muhiti `locmem` bo'lishi shart — aks holda
    `django.core.mail.outbox` bo'sh qoladi va xat testlari hech narsani
    tekshirmaydi.
    """
    from pathlib import Path

    from django.conf import settings

    declared = {}
    for path in (Path(settings.BASE_DIR) / "config" / "settings").glob("*.py"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("EMAIL_BACKEND"):
                declared[path.stem] = line

    assert "base" not in declared, "EMAIL_BACKEND base.py da e'lon qilinmasligi kerak"
    assert {"local", "production", "test"} <= set(declared)
    assert "locmem" in declared["test"]
    assert "smtp" in declared["production"]

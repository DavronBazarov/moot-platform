import io
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.audit.models import AuditLog
from apps.common.tests.helpers import ADMIN_ROLE, REP_ROLE, member_email, next_email
from apps.competitions.models import DeadlineType, SeasonDeadline
from apps.competitions.services import create_season_with_defaults
from apps.institutions.models import Institution
from apps.memorandums import services
from apps.memorandums.models import AnonymityStatus, MemorandumStatus, Side
from apps.notifications.models import Notification
from apps.teams.models import Team, TeamMember, TeamStatus

pytestmark = pytest.mark.django_db

CODE = "IDL-2026-A0001"


@pytest.fixture
def season():
    return create_season_with_defaults(name="S26", year=2026, slug="s26")


@pytest.fixture
def admin():
    return User.objects.create_user(email=next_email(ADMIN_ROLE), password="x", role=Roles.ADMIN)


@pytest.fixture
def team(season):
    rep = User.objects.create_user(email=next_email(REP_ROLE), password="x", role=Roles.TEAM)
    uni = Institution.get_or_create_by_name("Tashkent State University of Law")
    team = Team.objects.create(
        season=season,
        name="Digital Eagles",
        representative_user=rep,
        institution=uni,
        status=TeamStatus.APPROVED,
        anonymous_code=CODE,
    )
    TeamMember.objects.create(
        team=team, first_name="Aziz", last_name="Karimov", email=member_email()
    )
    return team


def pdf(name=f"{CODE}-claimant.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4 content")


def docx(name=f"{CODE}-claimant.docx"):
    return SimpleUploadedFile(name, b"PK\x03\x04 docx-bytes")


def set_deadline(season, minutes_from_now: int, side=DeadlineType.CLAIMANT_MEMORANDUM):
    return SeasonDeadline.objects.create(
        season=season,
        type=side,
        ends_at=timezone.now() + timedelta(minutes=minutes_from_now),
    )


# -- Jarima formulasi (BR-PEN) -------------------------------------------------


@pytest.mark.parametrize(
    ("late_minutes", "expected"),
    [(0, "0"), (1, "1"), (59, "1"), (60, "1"), (61, "3"), (120, "3"), (121, "5"), (300, "9")],
)
def test_penalty_formula(late_minutes, expected):
    config = {"first_hour_points": 1, "per_hour_points": 2, "max_hours": 24}
    assert services.compute_late_penalty(late_minutes, config) == Decimal(expected)


# -- Yuklash va versiyalash ----------------------------------------------------


def test_upload_on_time(team, admin, monkeypatch):
    from apps.memorandums import tasks

    monkeypatch.setattr(tasks, "_check_pdf_metadata", lambda f, w: [])
    monkeypatch.setattr(tasks, "_check_docx_metadata", lambda f, w: [])
    set_deadline(team.season, 60)
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    version = services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)
    memorandum.refresh_from_db()
    assert memorandum.status == MemorandumStatus.SUBMITTED
    assert memorandum.late_minutes == 0
    assert memorandum.penalty_points == 0
    assert version.version_number == 1
    assert version.pdf_checksum and version.editable_checksum
    # eager celery: skan o'tib faol bo'ladi
    version.refresh_from_db()
    memorandum.refresh_from_db()
    assert version.is_active
    assert memorandum.active_version == version
    assert memorandum.anonymity_status == AnonymityStatus.PASSED
    assert Notification.objects.filter(
        user=team.representative_user, title__icontains="Memorandum received"
    ).exists()


def test_reupload_increments_version(team):
    set_deadline(team.season, 60)
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)
    v2 = services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)
    assert v2.version_number == 2
    memorandum.refresh_from_db()
    assert memorandum.active_version_id == v2.pk
    assert memorandum.versions.count() == 2  # eski versiya o'chirilmaydi


def test_filename_must_contain_code(team):
    set_deadline(team.season, 60)
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    with pytest.raises(ValidationError, match="anonymous code"):
        services.upload_version(
            memorandum, pdf("claimant-memo.pdf"), docx(), actor=team.representative_user
        )


def test_filename_must_not_reveal_team(team):
    set_deadline(team.season, 60)
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    with pytest.raises(ValidationError, match="reveal"):
        services.upload_version(
            memorandum,
            pdf(f"{CODE}-eagles.pdf"),
            docx(),
            actor=team.representative_user,
        )


def test_wrong_extension_rejected(team):
    set_deadline(team.season, 60)
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    with pytest.raises(ValidationError, match="not allowed"):
        services.upload_version(
            memorandum,
            SimpleUploadedFile(f"{CODE}.exe", b"MZ"),
            docx(),
            actor=team.representative_user,
        )


def test_unapproved_team_blocked(season):
    rep = User.objects.create_user(email=next_email(REP_ROLE), password="x", role=Roles.TEAM)
    draft = Team.objects.create(season=season, name="Draft", representative_user=rep)
    with pytest.raises(ValidationError, match="approved"):
        services.get_or_create_memorandum(draft, Side.CLAIMANT)


# -- Kechikish va 24-soat qoidasi ----------------------------------------------


def test_late_upload_penalized(team):
    set_deadline(team.season, -90)  # 1.5 soat kechikkan
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)
    memorandum.refresh_from_db()
    assert memorandum.late_minutes == 90
    assert memorandum.penalty_points == Decimal("3")


def test_over_24h_blocked_and_disqualified(team):
    set_deadline(team.season, -60 * 25)  # 25 soat
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    with pytest.raises(services.SubmissionClosed):
        services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)
    memorandum.refresh_from_db()
    team.refresh_from_db()
    assert memorandum.status == MemorandumStatus.DISQUALIFIED
    assert team.written_stage_disqualified
    assert AuditLog.objects.filter(action="memorandum.disqualified").exists()


def test_late_exception_allows_submission(team, admin):
    set_deadline(team.season, -60 * 25)
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    with pytest.raises(services.SubmissionClosed):
        services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)
    memorandum.refresh_from_db()

    services.grant_late_exception(memorandum, actor=admin, reason="documented outage")
    memorandum.refresh_from_db()
    team.refresh_from_db()
    assert not team.written_stage_disqualified

    version = services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)
    assert version.version_number == 1
    memorandum.refresh_from_db()
    assert memorandum.status == MemorandumStatus.SUBMITTED


def test_penalty_override_requires_reason(team, admin):
    set_deadline(team.season, -90)
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)
    services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)
    with pytest.raises(ValidationError):
        services.override_penalty(memorandum, Decimal("1"), admin, reason=" ")
    services.override_penalty(memorandum, Decimal("1"), admin, reason="borderline case")
    memorandum.refresh_from_db()
    assert memorandum.penalty_points == Decimal("1")
    assert memorandum.penalty_overridden


# -- Umumiy nosozlik (FR-MEM-009) ----------------------------------------------


def test_extend_deadline_for_all_notifies_teams(team, admin):
    deadline = set_deadline(team.season, -30)
    Notification.objects.all().delete()
    new_end = timezone.now() + timedelta(hours=6)
    services.extend_deadline_for_all(
        team.season,
        DeadlineType.CLAIMANT_MEMORANDUM,
        new_end,
        actor=admin,
        reason="confirmed platform outage",
    )
    deadline.refresh_from_db()
    assert deadline.ends_at == new_end
    assert AuditLog.objects.filter(action="deadline.extended_for_all").exists()
    assert Notification.objects.count() == 1  # bitta approved jamoa


# -- Metadata tekshiruvi -------------------------------------------------------


def test_metadata_check_runs_and_flags(team, monkeypatch):
    set_deadline(team.season, 60)
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)

    from apps.memorandums import tasks

    monkeypatch.setattr(
        tasks, "_check_pdf_metadata", lambda f, w: ["PDF metadata /Author contains 'eagles'"]
    )
    monkeypatch.setattr(tasks, "_check_docx_metadata", lambda f, w: [])
    services.upload_version(memorandum, pdf(), docx(), actor=team.representative_user)
    memorandum.refresh_from_db()
    assert memorandum.anonymity_status == AnonymityStatus.FLAGGED
    version = memorandum.active_version
    assert version.metadata_check_result["issues"]


# -- Email metadata teshigi (XAVFSIZLIK INVARIANTI №1) --------------------------
#
# Bu ikki test `_forbidden_words()` dagi manzil qoidasini ushlab turadi.
# Identifikator telefondan email'ga ko'chgach, `/Author` maydoni birdan
# familiya varianti VA OTM domenini oshkor qila boshladi — qoidani olib
# tashlagan odam bu testlarni yiqitadi.


def _pdf_with_author(author: str) -> SimpleUploadedFile:
    """Haqiqiy PDF (pypdf o'qiy oladigan), `/Author` maydoni to'ldirilgan."""
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.add_metadata({"/Author": author})
    buffer = io.BytesIO()
    writer.write(buffer)
    return SimpleUploadedFile(f"{CODE}-claimant.pdf", buffer.getvalue())


def test_metadata_flags_member_email_local_part(team):
    """Manzil lokal qismidagi familiya varianti ham ushlanadi.

    "karimoff" `TeamMember.last_name` ("Karimov") bo'yicha qidiruvga TUSHMAYDI,
    "tsul" esa OTM nomi ("Tashkent State University of Law") ichida umuman
    uchramaydi — ikkalasi ham faqat manzil qoidasi tufayli topiladi.
    """
    from apps.memorandums import tasks

    member = team.members.get()
    member.email = "a.karimoff@tsul.uz"
    member.save(update_fields=["email"])
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)

    forbidden = tasks._forbidden_words(memorandum)
    assert "karimoff" in forbidden
    assert "tsul" in forbidden
    assert "karimoff" not in member.last_name.lower()
    assert "tsul" not in team.institution.name.lower()

    issues = tasks._check_pdf_metadata(_pdf_with_author("Prepared by a.karimoff"), forbidden)
    assert issues == ["PDF metadata /Author contains 'karimoff'"]


def test_public_mail_domain_is_not_flagged(team):
    """`gmail` hech kimni ko'rsatmaydi — uni taqiqlangan so'zga aylantirish
    deyarli har bir hujjatda yolg'on ogohlantirish berardi."""
    from apps.memorandums import tasks

    member = team.members.get()
    member.email = "aziz@gmail.com"
    member.save(update_fields=["email"])
    memorandum = services.get_or_create_memorandum(team, Side.CLAIMANT)

    forbidden = tasks._forbidden_words(memorandum)
    assert "gmail" not in forbidden

    assert tasks._check_pdf_metadata(_pdf_with_author("Exported via gmail.com"), forbidden) == []

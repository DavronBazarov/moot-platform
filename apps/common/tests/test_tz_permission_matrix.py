"""TZ §24.3: 9 ta majburiy permission testi — har biri TZ bandiga 1:1 mos."""

from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.common.tests.helpers import (
    ADMIN_PREFIX,
    JUDGE_PREFIX,
    REP_PREFIX,
    member_phone,
    next_phone,
)
from apps.competitions.models import DeadlineType, SeasonDeadline
from apps.competitions.services import create_season_with_defaults
from apps.judges.models import JudgeProfile, JudgeStatus
from apps.memorandums import services as memo_services
from apps.memorandums.models import Side
from apps.oral_rounds import services as round_services
from apps.oral_rounds.models import RoundStage
from apps.teams.models import Team, TeamMember, TeamStatus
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


def make_team(season, idx):
    rep = User.objects.create_user(phone=next_phone(REP_PREFIX), password="x", role=Roles.TEAM)
    team = Team.objects.create(
        season=season,
        name=f"Secret Team {idx}",
        representative_user=rep,
        status=TeamStatus.APPROVED,
        anonymous_code=f"IDL-2026-A{idx:04d}",
    )
    TeamMember.objects.create(
        team=team,
        first_name=f"Student{idx}",
        last_name=f"Surname{idx}",
        phone=member_phone(),
        student_document=SimpleUploadedFile(f"doc{idx}.pdf", b"%PDF"),
    )
    return team


def upload_memo(team, monkeypatch):
    from apps.memorandums import tasks

    monkeypatch.setattr(tasks, "_check_pdf_metadata", lambda f, w: [])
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


def make_judge(idx):
    user = User.objects.create_user(phone=next_phone(JUDGE_PREFIX), password="x", role=Roles.JUDGE)
    return JudgeProfile.objects.create(user=user, status=JudgeStatus.APPROVED)


# 1. Jamoa boshqa jamoa profilini (hujjatini) ko'ra olmaydi
def test_1_team_cannot_access_other_team_documents(client, season):
    team_a, team_b = make_team(season, 1), make_team(season, 2)
    member_b = team_b.members.first()
    client.force_login(team_a.representative_user)
    response = client.get(reverse("team_files:member-document", args=[member_b.pk, "student"]))
    assert response.status_code == 403


# 2. Jamoa boshqa jamoa memorandumini ko'ra olmaydi
def test_2_team_cannot_download_other_team_memorandum(client, season, monkeypatch):
    team_a, team_b = make_team(season, 1), make_team(season, 2)
    memo_b = upload_memo(team_b, monkeypatch)
    client.force_login(team_a.representative_user)
    response = client.get(
        reverse("memorandum_files:version-file", args=[memo_b.active_version.pk, "pdf"])
    )
    assert response.status_code == 403


# 3. Hakam jamoa haqiqiy nomini ko'ra olmaydi
def test_3_judge_never_sees_team_name(client, season, monkeypatch):
    team = make_team(season, 1)
    upload_memo(team, monkeypatch)
    make_judge(1), make_judge(2)
    admin = User.objects.create_user(phone=next_phone(ADMIN_PREFIX), password="x", role=Roles.ADMIN)
    wev_services.assign_judges(season, actor=admin)
    assignment = WrittenAssignment.objects.first()
    client.force_login(assignment.judge.user)

    for url in (
        reverse("written_evaluations:assignments"),
        reverse("written_evaluations:evaluate", args=[assignment.pk]),
    ):
        content = client.get(url).content.decode()
        assert "Secret Team" not in content
        assert team.anonymous_code in content


# 4. Hakam faqat biriktirilgan memorandumni ko'radi
def test_4_unassigned_judge_cannot_fetch_memorandum(client, season, monkeypatch):
    team = make_team(season, 1)
    upload_memo(team, monkeypatch)
    make_judge(1), make_judge(2)
    outsider = make_judge(3)
    admin = User.objects.create_user(phone=next_phone(ADMIN_PREFIX), password="x", role=Roles.ADMIN)
    wev_services.assign_judges(season, actor=admin)
    assignment = WrittenAssignment.objects.exclude(judge=outsider).first()

    client.force_login(outsider.user)
    assert (
        client.get(
            reverse("evaluation_files:assigned-memorandum", args=[assignment.pk])
        ).status_code
        == 403
    )
    assert (
        client.get(reverse("written_evaluations:evaluate", args=[assignment.pk])).status_code == 404
    )


# 5. Hakam boshqa hakam bahosini ko'rmaydi
def test_5_judge_cannot_see_other_judges_evaluation(client, season, monkeypatch):
    team = make_team(season, 1)
    upload_memo(team, monkeypatch)
    make_judge(1), make_judge(2)
    admin = User.objects.create_user(phone=next_phone(ADMIN_PREFIX), password="x", role=Roles.ADMIN)
    wev_services.assign_judges(season, actor=admin)
    a1, a2 = list(WrittenAssignment.objects.all())
    client.force_login(a1.judge.user)
    assert client.get(reverse("written_evaluations:evaluate", args=[a2.pk])).status_code == 404


# 6. Submit qilingan bahoni hakam o'zgartira olmaydi
def test_6_submitted_evaluation_locked(client, season, monkeypatch):
    team = make_team(season, 1)
    upload_memo(team, monkeypatch)
    make_judge(1), make_judge(2)
    admin = User.objects.create_user(phone=next_phone(ADMIN_PREFIX), password="x", role=Roles.ADMIN)
    wev_services.assign_judges(season, actor=admin)
    assignment = WrittenAssignment.objects.first()
    scores = {
        "legal_analysis_score": "9",
        "facts_score": "4",
        "sources_score": "3",
        "structure_score": "4",
        "formatting_score": "6",
    }
    wev_services.save_evaluation(assignment, scores, "", actor=assignment.judge.user, submit=True)
    client.force_login(assignment.judge.user)
    response = client.post(
        reverse("written_evaluations:evaluate", args=[assignment.pk]),
        {**scores, "action": "submit"},
    )
    assignment.evaluation.refresh_from_db()
    assert assignment.evaluation.total_score == 26  # o'zgarmagan
    assert response.status_code in (200, 302)  # read-only render yoki redirect


# 7. Raund operatori faqat taymerga kira oladi
def test_7_operator_token_grants_only_timer(client, season):
    make_team(season, 1), make_team(season, 2)
    admin = User.objects.create_user(phone=next_phone(ADMIN_PREFIX), password="x", role=Roles.ADMIN)
    stage = RoundStage.objects.create(season=season, name="Q", order=1, judge_count=3)
    round_services.generate_qualifying_pairings(stage, actor=admin)
    oral_round = stage.rounds.first()
    round_services.create_timers(oral_round)
    token = round_services.issue_operator_token(oral_round, actor=admin)

    ok = client.get(reverse("oral_rounds:operator", args=[oral_round.pk, token]))
    assert ok.status_code == 200
    # token boshqa sahifalarga kirish huquqini bermaydi (session yo'q)
    assert client.get(reverse("teams:dashboard")).status_code == 302
    assert client.get("/management/").status_code == 302
    # yolg'on token — 403
    bad = client.get(reverse("oral_rounds:operator", args=[oral_round.pk, "wrong"]))
    assert bad.status_code == 403


# 8. Oddiy admin superadmin yaratolmaydi (django-admin faqat is_staff uchun)
def test_8_regular_admin_cannot_create_superusers(client):
    admin = User.objects.create_user(phone=next_phone(ADMIN_PREFIX), password="x", role=Roles.ADMIN)
    client.force_login(admin)
    response = client.get("/django-admin/accounts/user/add/")
    assert response.status_code == 302  # is_staff=False → admin login sahifasiga


# 9. Ochiq foydalanuvchi private faylni ocholmaydi
def test_9_anonymous_cannot_access_private_files(client, season, monkeypatch):
    team = make_team(season, 1)
    memo = upload_memo(team, monkeypatch)
    member = team.members.first()
    for url in (
        reverse("memorandum_files:version-file", args=[memo.active_version.pk, "pdf"]),
        reverse("team_files:member-document", args=[member.pk, "student"]),
    ):
        response = client.get(url)
        assert response.status_code == 302  # login sahifasiga yo'naltiriladi
    # private_media to'g'ridan-to'g'ri URL orqali ochilmaydi
    assert client.get("/private_media/memorandums/").status_code == 404

"""TZ §24.5: to'liq mavsum senariysi — 15 qadam bitta oqimda.

Admin mavsum ochadi → jamoa ro'yxatdan o'tadi → tasdiq + shifr → Fabula →
savol → izoh → 2 memorandum → hakam taqsimoti → yozma baholash → raundlar →
og'zaki baholar → natijalar → e'lon → sertifikat.
"""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.cases import services as case_services
from apps.cases.models import CaseFile, Clarification, ClarificationBatch, QuestionStatus
from apps.certificates import services as cert_services
from apps.certificates.models import CertificateType
from apps.common.tests.helpers import (
    ADMIN_ROLE,
    JUDGE_ROLE,
    REP_ROLE,
    member_email,
    next_email,
)
from apps.competitions.models import DeadlineType, SeasonDeadline, SeasonStatus
from apps.competitions.services import create_season_with_defaults
from apps.judges.models import JudgeProfile, JudgeStatus
from apps.memorandums import services as memo_services
from apps.memorandums.models import Side
from apps.oral_rounds import services as round_services
from apps.oral_rounds.models import RoundStage, StageType
from apps.results import services as result_services
from apps.results.models import ResultStatus
from apps.teams import services as team_services
from apps.teams.models import Coach, Team, TeamMember
from apps.written_evaluations import services as wev_services
from apps.written_evaluations.models import WrittenAssignment

pytestmark = pytest.mark.django_db

WRITTEN_SCORES = {
    "legal_analysis_score": "9",
    "facts_score": "4",
    "sources_score": "3",
    "structure_score": "4",
    "formatting_score": "6",
}  # 26
ORAL_HIGH = dict.fromkeys(
    (
        "legal_knowledge_score",
        "answers_score",
        "advocacy_score",
        "rebuttal_score",
        "etiquette_score",
    ),
    "13",
)  # 65
ORAL_LOW = dict.fromkeys(ORAL_HIGH, "10")  # 50


def test_full_season_scenario(client, monkeypatch):
    from apps.memorandums import tasks

    monkeypatch.setattr(tasks, "_check_pdf_metadata", lambda f, w: [])
    monkeypatch.setattr(tasks, "_check_docx_metadata", lambda f, w: [])

    # 1. Admin mavsum ochadi
    admin = User.objects.create_user(email=next_email(ADMIN_ROLE), password="x", role=Roles.ADMIN)
    season = create_season_with_defaults(
        name="Season 2026", year=2026, slug="s2026", is_current=True
    )
    for dtype in DeadlineType.values:
        SeasonDeadline.objects.create(
            season=season, type=dtype, ends_at=timezone.now() + timedelta(days=30)
        )

    # 2-3. Ikki jamoa ro'yxatdan o'tadi va admin tasdiqlaydi; 4. shifr beriladi
    teams = []
    for i in (1, 2):
        # Manzil TASDIQLANGAN: tasdiqlanmagan hisob ariza topshira olmaydi
        # (FR-AUTH-002).
        rep = User.objects.create_user(
            email=next_email(REP_ROLE),
            password="x",
            role=Roles.TEAM,
            email_verified_at=timezone.now(),
        )
        team = Team.objects.create(
            season=season,
            name=f"University Team {i}",
            representative_user=rep,
            consent_confirmed=True,
        )
        for j in (1, 2):
            TeamMember.objects.create(
                team=team,
                first_name=f"Student{i}{j}",
                last_name=f"Surname{i}{j}",
                email=member_email(),
            )
        Coach.objects.create(team=team, first_name="Coach", last_name=f"C{i}")
        team_services.submit_team(team, actor=rep)
        team_services.start_review(team, actor=admin)
        team_services.approve_team(team, actor=admin)
        team.refresh_from_db()
        assert team.anonymous_code.startswith("IDL-2026-")
        teams.append(team)
    team_a, team_b = teams

    # 5. Fabula e'lon qilinadi
    case = CaseFile.objects.create(
        season=season, title="The Case", file=SimpleUploadedFile("case.pdf", b"%PDF")
    )
    case_services.publish_case_file(case, actor=admin)

    # 6-7. Jamoa savol beradi, admin izoh e'lon qiladi
    question = case_services.submit_question(team_a, "What law applies?")
    case_services.set_question_status(question, QuestionStatus.UNDER_REVIEW, actor=admin)
    case_services.set_question_status(question, QuestionStatus.ACCEPTED, actor=admin)
    batch = ClarificationBatch.objects.create(season=season, title="Clarifications 1")
    Clarification.objects.create(
        season=season,
        batch=batch,
        question=question,
        public_question="What law applies? (anonymized)",
        answer="The fictional code.",
        display_order=1,
    )
    case_services.publish_batch(batch, actor=admin)
    question.refresh_from_db()
    assert question.status == QuestionStatus.INCLUDED

    # 8. Har bir jamoa ikkita memorandum topshiradi
    for team in teams:
        for side in (Side.CLAIMANT, Side.RESPONDENT):
            memorandum = memo_services.get_or_create_memorandum(team, side)
            memo_services.upload_version(
                memorandum,
                SimpleUploadedFile(f"{team.anonymous_code}-{side}.pdf", b"%PDF"),
                SimpleUploadedFile(f"{team.anonymous_code}-{side}.docx", b"PK"),
                actor=team.representative_user,
            )

    # 9. Admin hakamlarni avtomatik taqsimlaydi
    judges = []
    for _i in range(4):
        user = User.objects.create_user(
            email=next_email(JUDGE_ROLE), password="x", role=Roles.JUDGE
        )
        judges.append(JudgeProfile.objects.create(user=user, status=JudgeStatus.APPROVED))
    report = wev_services.assign_judges(season, actor=admin)
    assert report["assigned"] == 8 and not report["skipped"]  # 4 memo × 2 hakam

    # 10. Hakamlar yozma baholaydi
    for assignment in WrittenAssignment.objects.all():
        wev_services.save_evaluation(
            assignment, WRITTEN_SCORES, "ok", actor=assignment.judge.user, submit=True
        )

    # 11. Raundlar generatsiya qilinadi
    stage = RoundStage.objects.create(
        season=season, name="Qualifying", order=1, type=StageType.QUALIFYING, judge_count=3
    )
    pairing = round_services.generate_qualifying_pairings(stage, actor=admin)
    assert pairing["created"] == 1
    oral_round = stage.rounds.first()
    round_services.assign_round_judges(oral_round, actor=admin)
    round_services.create_timers(oral_round)

    # Taymer ishlaydi va server hisobida tiklanadi
    timer = oral_round.timers.first()
    round_services.timer_action(timer, "start", operator="Volunteer")
    round_services.timer_action(timer, "finish", operator="Volunteer")
    assert timer.audit_data[-1]["action"] == "finish"

    # 12. Og'zaki baholar kiritiladi (A yuqori, B past)
    for round_judge in oral_round.judges.select_related("judge"):
        for team in (oral_round.claimant_team, oral_round.respondent_team):
            round_services.submit_oral_evaluation(
                oral_round,
                round_judge.judge,
                team,
                ORAL_HIGH if team == team_a else ORAL_LOW,
                "",
                actor=round_judge.judge.user,
            )
    round_services.finalize_round(oral_round, actor=admin)
    oral_round.refresh_from_db()
    assert oral_round.winner_team == team_a

    # 13. Natijalar hisoblanadi
    ranked = result_services.calculate_season_results(season, actor=admin)
    assert ranked[0].team == team_a and ranked[0].rank == 1
    # yozma: (26-0)avg=26 → 26/30*100=86.67; og'zaki A: 65/75*100=86.67
    # final A = 86.67*0.3 + 86.67*0.7 = 86.67
    assert ranked[0].final_score == Decimal("86.67")

    # 14. Admin tasdiqlab e'lon qiladi — ochiq sahifada ko'rinadi
    public_before = client.get(reverse("results:public")).content.decode()
    assert "University Team 1" not in public_before  # e'longacha ko'rinmaydi
    result_services.set_results_status(season, ResultStatus.UNDER_REVIEW, actor=admin)
    result_services.set_results_status(season, ResultStatus.APPROVED, actor=admin)
    result_services.set_results_status(season, ResultStatus.PUBLISHED, actor=admin)
    public_after = client.get(reverse("results:public")).content.decode()
    assert "University Team 1" in public_after

    # 15. Sertifikat yaratiladi va ochiq sahifada tekshiriladi
    certificate = cert_services.generate_certificate(
        season=season,
        recipient_type=CertificateType.WINNER,
        recipient_name="University Team 1",
        award_title="Competition Champion",
        actor=admin,
    )
    verify = client.get(reverse("certificates:verify"), {"code": certificate.verification_code})
    assert b"Valid certificate" in verify.content

    # Bonus: mavsum arxivlanadi va read-only bo'ladi
    from apps.competitions.services import archive_season

    archive_season(season, actor=admin)
    season.refresh_from_db()
    assert season.status == SeasonStatus.ARCHIVED

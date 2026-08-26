import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.audit.models import AuditLog
from apps.common.tests.helpers import ADMIN_ROLE, JUDGE_ROLE, REP_ROLE, next_email
from apps.competitions.services import create_season_with_defaults
from apps.institutions.models import Institution
from apps.judges import services
from apps.judges.models import (
    ConflictDeclaration,
    DeclarationType,
    JudgeDocument,
    JudgeProfile,
    JudgeStatus,
)
from apps.notifications.models import Notification
from apps.teams.models import Team

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin():
    return User.objects.create_user(email=next_email(ADMIN_ROLE), password="x", role=Roles.ADMIN)


@pytest.fixture
def judge_profile():
    # Manzil TASDIQLANGAN: tasdiqlanmagan hisob ariza topshira olmaydi
    # (FR-AUTH-002, `apps.accounts.services.require_verified_email`).
    user = User.objects.create_user(
        email=next_email(JUDGE_ROLE),
        password="x",
        role=Roles.JUDGE,
        email_verified_at=timezone.now(),
    )
    return JudgeProfile.objects.create(user=user, organization="Law Firm")


def add_document(profile):
    JudgeDocument.objects.create(
        judge=profile,
        file=SimpleUploadedFile("cv.pdf", b"%PDF-1.4 test"),
    )


def test_submit_requires_document(judge_profile):
    with pytest.raises(ValidationError, match="document"):
        services.submit_application(judge_profile, actor=judge_profile.user)


def test_full_approval_flow_notifies_the_judge(judge_profile, admin):
    add_document(judge_profile)
    services.submit_application(judge_profile, actor=judge_profile.user)
    assert judge_profile.status == JudgeStatus.SUBMITTED
    assert judge_profile.submitted_at is not None

    services.start_review(judge_profile, actor=admin)
    services.approve_judge(judge_profile, actor=admin)
    judge_profile.refresh_from_db()
    assert judge_profile.status == JudgeStatus.APPROVED
    assert judge_profile.approved_by == admin

    # Yagona kanal — kabinet bildirishnomasi (email loyihada yo'q).
    titles = list(
        Notification.objects.filter(user=judge_profile.user).values_list("title", flat=True)
    )
    assert any("received" in title for title in titles)
    assert any("approved" in title for title in titles)


def test_invalid_transition(judge_profile, admin):
    with pytest.raises(services.InvalidTransition):
        services.approve_judge(judge_profile, actor=admin)


def test_suspend_and_reinstate(judge_profile, admin):
    add_document(judge_profile)
    services.submit_application(judge_profile, actor=judge_profile.user)
    services.start_review(judge_profile, actor=admin)
    services.approve_judge(judge_profile, actor=admin)

    services.suspend_judge(judge_profile, actor=admin, reason="conflict found")
    assert judge_profile.status == JudgeStatus.SUSPENDED
    services.reinstate_judge(judge_profile, actor=admin)
    assert judge_profile.status == JudgeStatus.APPROVED


def test_workload_change_audited(judge_profile, admin):
    services.set_workload(judge_profile, actor=admin, max_written=6, max_oral=2)
    judge_profile.refresh_from_db()
    assert judge_profile.max_written_assignments == 6
    assert AuditLog.objects.filter(action="judge.workload_changed").exists()


def test_conflict_detection_by_team_and_institution(judge_profile):
    season = create_season_with_defaults(name="S26", year=2026, slug="s26")
    uni = Institution.get_or_create_by_name("TSUL")
    rep = User.objects.create_user(email=next_email(REP_ROLE), password="x", role=Roles.TEAM)
    team = Team.objects.create(
        season=season,
        name="Alpha",
        representative_user=rep,
        institution=uni,
    )

    assert not services.has_conflict_with_team(judge_profile, team)

    declaration = ConflictDeclaration.objects.create(
        season=season,
        judge=judge_profile,
        institution=uni,
        declaration_type=DeclarationType.INSTITUTION,
        has_conflict=True,
    )
    services.confirm_declaration(declaration, actor=judge_profile.user)
    assert declaration.confirmed_at is not None
    assert services.has_conflict_with_team(judge_profile, team)
    assert AuditLog.objects.filter(action="judge.conflict_declared").exists()

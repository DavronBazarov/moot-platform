import re

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.audit.models import AuditLog
from apps.common.tests.helpers import ADMIN_ROLE, REP_ROLE, member_email, next_email
from apps.competitions.services import create_season_with_defaults
from apps.institutions.models import Institution
from apps.teams import services
from apps.teams.models import Team, TeamMember, TeamStatus

pytestmark = pytest.mark.django_db


@pytest.fixture
def season():
    return create_season_with_defaults(name="Season 2026", year=2026, slug="season-2026")


@pytest.fixture
def admin():
    return User.objects.create_user(email=next_email(ADMIN_ROLE), password="x", role=Roles.ADMIN)


def make_team(season, name="Team Alpha", institution=None, members=2):
    # Manzil TASDIQLANGAN: tasdiqlanmagan hisob ariza topshira olmaydi
    # (FR-AUTH-002, `apps.accounts.services.require_verified_email`).
    rep = User.objects.create_user(
        email=next_email(REP_ROLE),
        password="x",
        role=Roles.TEAM,
        email_verified_at=timezone.now(),
    )
    team = Team.objects.create(
        season=season,
        name=name,
        representative_user=rep,
        institution=institution,
        consent_confirmed=True,
    )
    for i in range(members):
        TeamMember.objects.create(
            team=team,
            first_name=f"Name{i}",
            last_name=f"Surname{i}",
            email=member_email(),
        )
    return team


# -- Shifr generatori (FR-TEAM-010) -------------------------------------------


def test_code_format():
    code = services.generate_anonymous_code(2026)
    assert re.fullmatch(r"IDL-2026-[A-Z]\d{4}", code)


def test_assign_code_unique_and_audited(season, admin):
    team = make_team(season)
    code = services.assign_anonymous_code(team, actor=admin)
    team.refresh_from_db()
    assert team.anonymous_code == code
    assert AuditLog.objects.filter(action="team.code_assigned", object_id=str(team.pk)).exists()


def test_override_code_requires_reason(season, admin):
    team = make_team(season)
    services.assign_anonymous_code(team, actor=admin)
    with pytest.raises(ValidationError):
        services.override_anonymous_code(team, "IDL-2026-Z9999", admin, reason="  ")
    services.override_anonymous_code(team, "IDL-2026-Z9999", admin, reason="collision")
    team.refresh_from_db()
    assert team.anonymous_code == "IDL-2026-Z9999"
    assert AuditLog.objects.filter(action="team.code_overridden").count() == 1


# -- Holat mashinasi (FR-TEAM-007) ---------------------------------------------


def test_full_happy_path(season, admin):
    team = make_team(season)
    services.submit_team(team, actor=team.representative_user)
    assert team.status == TeamStatus.SUBMITTED
    assert team.submitted_at is not None

    services.start_review(team, actor=admin)
    services.approve_team(team, actor=admin)
    team.refresh_from_db()
    assert team.status == TeamStatus.APPROVED
    assert team.approved_by == admin
    assert team.anonymous_code  # shifr avtomatik biriktirildi


def test_invalid_transition_blocked(season, admin):
    team = make_team(season)
    with pytest.raises(services.InvalidTransition):
        services.approve_team(team, actor=admin)  # Draft → Approved mumkin emas


def test_needs_correction_resubmit_cycle(season, admin):
    team = make_team(season)
    services.submit_team(team, actor=team.representative_user)
    services.start_review(team, actor=admin)
    services.return_for_correction(team, actor=admin, comment="Fix docs")
    assert team.status == TeamStatus.NEEDS_CORRECTION
    assert team.admin_comment == "Fix docs"
    services.submit_team(team, actor=team.representative_user)
    assert team.status == TeamStatus.SUBMITTED


# -- Validatsiyalar ------------------------------------------------------------


def test_min_members_enforced(season):
    team = make_team(season, members=1)
    with pytest.raises(ValidationError, match="at least 2"):
        services.submit_team(team, actor=team.representative_user)


def test_max_members_enforced(season):
    team = make_team(season, members=5)
    with pytest.raises(ValidationError, match="at most 4"):
        services.submit_team(team, actor=team.representative_user)


def test_student_cannot_be_in_two_teams(season):
    team_a = make_team(season, name="Team A")
    services.submit_team(team_a, actor=team_a.representative_user)

    team_b = make_team(season, name="Team B")
    # FR-TEAM-005 talabani AYNAN email manzili bo'yicha taniydi — shuning uchun
    # dublikat "bir xil ism" emas, "bir xil manzil" bilan yaratiladi.
    TeamMember.objects.create(
        team=team_b,
        first_name="Dup",
        last_name="Student",
        email=team_a.members.first().email,
    )
    with pytest.raises(ValidationError, match="already registered"):
        services.submit_team(team_b, actor=team_b.representative_user)


def test_university_limit_default_one(season):
    uni = Institution.get_or_create_by_name("Tashkent State University of Law")
    team_a = make_team(season, name="Team A", institution=uni)
    services.submit_team(team_a, actor=team_a.representative_user)

    team_b = make_team(season, name="Team B", institution=uni)
    with pytest.raises(ValidationError, match="limit"):
        services.submit_team(team_b, actor=team_b.representative_user)


def test_university_limit_overridable(season):
    season.settings = {"max_teams_per_university": 2}
    season.save(update_fields=["settings"])
    uni = Institution.get_or_create_by_name("TSUL")
    team_a = make_team(season, name="Team A", institution=uni)
    services.submit_team(team_a, actor=team_a.representative_user)
    team_b = make_team(season, name="Team B", institution=uni)
    services.submit_team(team_b, actor=team_b.representative_user)  # xato bermasligi kerak


def test_consent_required(season):
    team = make_team(season)
    team.consent_confirmed = False
    team.save(update_fields=["consent_confirmed"])
    with pytest.raises(ValidationError, match="Consent"):
        services.submit_team(team, actor=team.representative_user)


# -- Institution normalizatsiya (§12.3) ----------------------------------------


def test_institution_dedup_by_normalized_name():
    a = Institution.get_or_create_by_name("Tashkent  State University of Law")
    b = Institution.get_or_create_by_name("tashkent state university of law")
    assert a.pk == b.pk

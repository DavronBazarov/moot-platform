import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.audit.models import AuditLog
from apps.common.tests.helpers import ADMIN_ROLE, REP_ROLE, next_email
from apps.competitions.models import SeasonStatus
from apps.competitions.services import archive_season, create_season_with_defaults
from apps.teams.models import Team, TeamStatus
from apps.teams.services import submit_team

pytestmark = pytest.mark.django_db


def test_archive_season_read_only():
    season = create_season_with_defaults(name="Old", year=2025, slug="old", is_current=True)
    admin = User.objects.create_user(email=next_email(ADMIN_ROLE), password="x", role=Roles.ADMIN)
    archive_season(season, actor=admin)
    season.refresh_from_db()
    assert season.status == SeasonStatus.ARCHIVED
    assert not season.is_current
    assert AuditLog.objects.filter(action="season.archived").exists()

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
        name="Late Team",
        representative_user=rep,
        status=TeamStatus.DRAFT,
        consent_confirmed=True,
    )
    with pytest.raises(ValidationError, match="archived"):
        submit_team(team, actor=rep)

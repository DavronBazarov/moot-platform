"""TZ §24.4: 9 ta biznes qoidasi testi.

1,2,4,5,6,7,8,9-qoidalar allaqachon maxsus test fayllarida qamrab olingan:
- 1-2 (2-4 a'zo): apps/teams/tests/test_services.py::test_min/max_members_enforced
- 4 (talaba dublikati): apps/teams/tests/test_services.py::test_student_cannot_be_in_two_teams
- 5 (24 soat): apps/memorandums/tests/test_services.py::test_over_24h_blocked_and_disqualified
- 6 (aynan 2 hakam): apps/written_evaluations/tests/test_services.py::test_assign_two_judges_each
- 7 (conflict hakam): apps/written_evaluations/tests/test_services.py::test_assign_respects_conflict
- 8 (publishgacha yashirin): apps/results/tests/test_public_results.py + test_tz_e2e.py
- 9 (manfiy bo'lmaydi): apps/results/tests/test_services.py::test_penalties_subtracted_with_floor

Bu fayl qolgan 3-qoidani (1 murabbiy) yopadi.
"""

import pytest
from django.db import IntegrityError

from apps.accounts.models import Roles, User
from apps.common.tests.helpers import REP_PREFIX, next_phone
from apps.competitions.services import create_season_with_defaults
from apps.teams.models import Coach, Team

pytestmark = pytest.mark.django_db


def test_3_at_most_one_coach_per_team():
    """TZ FR-TEAM-003 (Nizom ustun): jamoaga ko'pi bilan 1 murabbiy."""
    season = create_season_with_defaults(name="S", year=2026, slug="s")
    rep = User.objects.create_user(phone=next_phone(REP_PREFIX), password="x", role=Roles.TEAM)
    team = Team.objects.create(season=season, name="T", representative_user=rep)
    Coach.objects.create(team=team, first_name="First", last_name="Coach")
    with pytest.raises(IntegrityError):
        Coach.objects.create(team=team, first_name="Second", last_name="Coach")

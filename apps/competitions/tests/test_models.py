from decimal import Decimal

import pytest
from django.db import IntegrityError

from apps.competitions.models import (
    DeadlineType,
    Season,
    SeasonDeadline,
    SeasonScoringConfig,
    SeasonStatus,
)

pytestmark = pytest.mark.django_db


def _make_season(**overrides) -> Season:
    fields = {
        "name": "IDL Moot 2026",
        "year": 2026,
        "slug": "idl-moot-2026",
        "status": SeasonStatus.DRAFT,
    }
    fields.update(overrides)
    return Season.objects.create(**fields)


def test_only_one_season_can_be_current():
    first = _make_season(slug="season-a", is_current=True)
    second = _make_season(slug="season-b", is_current=True)

    first.refresh_from_db()
    second.refresh_from_db()

    assert first.is_current is False
    assert second.is_current is True
    assert Season.objects.filter(is_current=True).count() == 1


def test_setting_is_current_false_does_not_clear_others():
    current = _make_season(slug="season-current", is_current=True)
    other = _make_season(slug="season-other", is_current=False)

    other.description = "updated"
    other.save()

    current.refresh_from_db()
    assert current.is_current is True


def test_season_deadline_unique_per_type():
    season = _make_season()
    SeasonDeadline.objects.create(
        season=season,
        type=DeadlineType.TEAM_REGISTRATION,
        ends_at="2026-01-15T23:59:00+05:00",
    )
    with pytest.raises(IntegrityError):
        SeasonDeadline.objects.create(
            season=season,
            type=DeadlineType.TEAM_REGISTRATION,
            ends_at="2026-02-15T23:59:00+05:00",
        )


def test_season_deadline_same_type_allowed_for_different_seasons():
    season_a = _make_season(slug="season-a")
    season_b = _make_season(slug="season-b", year=2027)

    SeasonDeadline.objects.create(
        season=season_a,
        type=DeadlineType.TEAM_REGISTRATION,
        ends_at="2026-01-15T23:59:00+05:00",
    )
    deadline_b = SeasonDeadline.objects.create(
        season=season_b,
        type=DeadlineType.TEAM_REGISTRATION,
        ends_at="2027-01-15T23:59:00+05:00",
    )
    assert deadline_b.pk is not None


def test_scoring_config_defaults():
    season = _make_season()
    config = SeasonScoringConfig.objects.create(season=season)

    assert config.written_weight == Decimal("30")
    assert config.oral_weight == Decimal("70")
    assert config.decimal_step == Decimal("0.5")
    assert config.tie_break_config == [
        "oral",
        "written",
        "wins",
        "judges_decision",
        "admin_decision",
    ]
    assert config.late_penalty_config == {
        "first_hour_points": 1,
        "per_hour_points": 2,
        "max_hours": 24,
    }


def test_only_one_season_can_be_current_at_a_time():
    """`save()` moves the flag rather than duplicating it."""
    first = Season.objects.create(name="First", year=2030, slug="first-2030", is_current=True)
    second = Season.objects.create(name="Second", year=2031, slug="second-2031", is_current=True)

    first.refresh_from_db()
    assert not first.is_current
    assert second.is_current
    assert Season.objects.filter(is_current=True).count() == 1


def test_the_database_refuses_two_current_seasons():
    """The invariant must survive code that never calls `save()`.

    `update()`, `bulk_create()` and raw SQL all skip the model's `save()`,
    and two current seasons leave the public site choosing one at random.
    """
    Season.objects.create(name="First", year=2030, slug="first-2030", is_current=True)
    Season.objects.create(name="Second", year=2031, slug="second-2031")

    with pytest.raises(IntegrityError):
        Season.objects.filter(slug__in=["first-2030", "second-2031"]).update(is_current=True)

from decimal import Decimal

import pytest

from apps.competitions.models import DeadlineType, Season, SeasonDeadline, SeasonStatus
from apps.competitions.selectors import get_current_season, get_season_deadline
from apps.competitions.services import create_season_with_defaults, set_current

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


def test_get_current_season_returns_none_when_unset():
    _make_season()
    assert get_current_season() is None


def test_get_current_season_returns_flagged_season():
    _make_season(slug="season-a")
    current = _make_season(slug="season-b", is_current=True)

    assert get_current_season() == current


def test_set_current_clears_previous_current_season():
    first = _make_season(slug="season-a", is_current=True)
    second = _make_season(slug="season-b")

    set_current(second)
    first.refresh_from_db()

    assert get_current_season() == second
    assert first.is_current is False


def test_get_season_deadline_returns_matching_deadline():
    season = _make_season()
    deadline = SeasonDeadline.objects.create(
        season=season,
        type=DeadlineType.CASE_RELEASE,
        ends_at="2026-03-01T23:59:00+05:00",
    )

    result = get_season_deadline(season, DeadlineType.CASE_RELEASE)
    assert result == deadline


def test_get_season_deadline_returns_none_when_missing():
    season = _make_season()
    assert get_season_deadline(season, DeadlineType.CASE_RELEASE) is None


def test_create_season_with_defaults_creates_scoring_config():
    season = create_season_with_defaults(
        name="IDL Moot 2026",
        year=2026,
        slug="idl-moot-2026",
    )

    assert season.pk is not None
    assert hasattr(season, "scoring_config")
    config = season.scoring_config
    assert config.written_weight == Decimal("30")
    assert config.oral_weight == Decimal("70")
    assert config.decimal_step == Decimal("0.5")

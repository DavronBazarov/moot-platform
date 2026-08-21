"""Season and deadline form validation.

Every case here was reachable before the forms grew a `clean()`: a season
could end before it began, sit in a year its own dates disagreed with, or
carry a time zone that does not exist. None of it fails loudly — it just
makes the public calendar and the rankings quietly wrong — so each one is
pinned by a test.
"""

from __future__ import annotations

import pytest
from django.utils import timezone
from django.utils.timezone import localdate

from apps.competitions.forms import (
    MAX_SEASON_YEAR,
    MIN_SEASON_YEAR,
    SeasonDeadlineForm,
    SeasonForm,
)
from apps.competitions.models import DeadlineType, Season, SeasonStatus

pytestmark = pytest.mark.django_db


def season_payload(**overrides) -> dict:
    payload = {
        "name": "Test Season",
        "year": 2030,
        "slug": "test-season-2030",
        "description": "",
        "timezone": "Asia/Tashkent",
        "language": "en",
        "status": SeasonStatus.DRAFT,
    }
    payload.update(overrides)
    return payload


def at(moment: str):
    return timezone.make_aware(timezone.datetime.fromisoformat(moment))


# -- Season ---------------------------------------------------------------


def test_valid_season_is_accepted():
    assert SeasonForm(season_payload()).is_valid()


@pytest.mark.parametrize("year", [1, MIN_SEASON_YEAR - 1, MAX_SEASON_YEAR + 1, 99999])
def test_year_outside_the_plausible_range_is_rejected(year):
    form = SeasonForm(season_payload(year=year))

    assert not form.is_valid()
    assert "year" in form.errors


@pytest.mark.parametrize("year", [MIN_SEASON_YEAR, MAX_SEASON_YEAR])
def test_year_at_the_boundary_is_accepted(year):
    assert SeasonForm(season_payload(year=year, slug=f"edge-{year}")).is_valid()


def test_new_season_defaults_to_the_current_year():
    assert SeasonForm()["year"].value() == localdate().year


def test_editing_a_season_keeps_its_own_year():
    """The default must not overwrite a season that already has a year.

    `Season.pk` is a UUID with a default, so an unsaved instance already
    carries one — `if not self.instance.pk` would never fire and the default
    would leak into every edit form.
    """
    season = Season.objects.create(name="Older", year=2033, slug="older-2033")

    assert SeasonForm(instance=season)["year"].value() == 2033


def test_a_new_season_may_take_the_current_flag_from_another():
    """The form must not refuse what `save()` is about to make true.

    `validate_constraints()` checks the incoming row against the database as
    it stands *before* the save, and `Season.save()` moves the flag rather
    than adding a second one. Without an exemption the form rejects every
    attempt to hand the flag over — which is the only way it is ever handed
    over through the UI.
    """
    Season.objects.create(name="Old", year=2029, slug="old-2029", is_current=True)

    form = SeasonForm(season_payload(is_current=True))

    assert form.is_valid(), form.errors


def test_the_flag_actually_moves_when_the_form_is_saved():
    old = Season.objects.create(name="Old", year=2029, slug="old-2029", is_current=True)

    form = SeasonForm(season_payload(is_current=True))
    assert form.is_valid(), form.errors
    form.save()

    old.refresh_from_db()
    assert not old.is_current
    assert Season.objects.filter(is_current=True).count() == 1


def test_unknown_time_zone_is_rejected():
    form = SeasonForm(season_payload(timezone="Mars/Olympus"))

    assert not form.is_valid()
    assert "timezone" in form.errors


def test_language_is_limited_to_the_site_languages():
    form = SeasonForm(season_payload(language="zz"))

    assert not form.is_valid()
    assert "language" in form.errors


def test_season_cannot_end_before_it_starts():
    form = SeasonForm(season_payload(starts_at="2030-12-01T10:00", ends_at="2030-01-01T10:00"))

    assert not form.is_valid()
    assert "ends_at" in form.errors


def test_season_may_span_the_new_year():
    """December to March is a real schedule, not a mistake."""
    form = SeasonForm(season_payload(starts_at="2030-12-01T10:00", ends_at="2031-03-01T10:00"))

    assert form.is_valid(), form.errors


def test_date_far_from_the_declared_year_is_rejected():
    form = SeasonForm(season_payload(starts_at="2035-01-01T10:00"))

    assert not form.is_valid()
    assert "starts_at" in form.errors


def test_blank_slug_is_built_from_the_name_and_year():
    form = SeasonForm(season_payload(name="Moot Trial", slug=""))

    assert form.is_valid(), form.errors
    assert form.cleaned_data["slug"] == "moot-trial-2030"


def test_blank_slug_does_not_repeat_a_year_the_name_already_carries():
    """ "International Digital Law Moot 2027" must not become `…-2027-2027`."""
    form = SeasonForm(season_payload(name="Moot Trial 2030", slug=""))

    assert form.is_valid(), form.errors
    assert form.cleaned_data["slug"] == "moot-trial-2030"


def test_blank_slug_that_would_collide_is_reported_not_silently_reused():
    Season.objects.create(name="Moot Trial", year=2030, slug="moot-trial-2030")

    form = SeasonForm(season_payload(name="Moot Trial", slug=""))

    assert not form.is_valid()
    assert "slug" in form.errors


# -- Deadline -------------------------------------------------------------


@pytest.fixture
def season():
    return Season.objects.create(
        name="Bounded Season",
        year=2030,
        slug="bounded-2030",
        starts_at=at("2030-01-15T09:00"),
        ends_at=at("2030-12-20T18:00"),
    )


def deadline_form(season, **overrides) -> SeasonDeadlineForm:
    payload = {
        "type": DeadlineType.APPEALS,
        "ends_at": "2030-11-01T10:00",
        "is_hard_deadline": True,
        "description_uz": "",
        "description_ru": "",
        "description_en": "",
    }
    payload.update(overrides)
    form = SeasonDeadlineForm(payload)
    form.instance.season = season
    return form


def test_deadline_inside_the_season_is_accepted(season):
    assert deadline_form(season).is_valid()


def test_deadline_cannot_end_before_it_opens(season):
    form = deadline_form(season, starts_at="2030-11-01T10:00", ends_at="2030-02-01T10:00")

    assert not form.is_valid()
    assert "ends_at" in form.errors


def test_deadline_before_the_season_starts_is_rejected(season):
    form = deadline_form(season, ends_at="2029-01-01T10:00")

    assert not form.is_valid()
    assert "ends_at" in form.errors


def test_deadline_after_the_season_ends_is_rejected(season):
    form = deadline_form(season, ends_at="2031-06-01T10:00")

    assert not form.is_valid()
    assert "ends_at" in form.errors


def test_season_without_a_window_does_not_constrain_its_deadlines():
    """Most seasons never set `starts_at`/`ends_at`; those must stay usable."""
    open_season = Season.objects.create(name="Open", year=2030, slug="open-2030")

    assert deadline_form(open_season, ends_at="2029-01-01T10:00").is_valid()

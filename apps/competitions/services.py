from typing import Any

from django.db import transaction

from apps.competitions.models import Season, SeasonScoringConfig


def create_season_with_defaults(**fields: Any) -> Season:
    """Yangi mavsum va unga bog'liq standart `SeasonScoringConfig`ni atomik yaratadi."""
    with transaction.atomic():
        season = Season.objects.create(**fields)
        SeasonScoringConfig.objects.create(season=season)
    return season


def set_current(season: Season) -> Season:
    """Berilgan mavsumni joriy (`is_current=True`) deb belgilaydi.

    Boshqa mavsumlarning `is_current` bayrog'i `Season.save()` orqali avtomatik tozalanadi.
    """
    season.is_current = True
    season.save()
    return season

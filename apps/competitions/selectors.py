from apps.competitions.models import Season, SeasonDeadline


def get_current_season() -> Season | None:
    """Hozirgi faol mavsumni qaytaradi (`is_current=True`), yo'q bo'lsa None."""
    return Season.objects.filter(is_current=True).first()


def get_season_deadline(season: Season, deadline_type: str) -> SeasonDeadline | None:
    """Berilgan mavsum uchun ma'lum turdagi muddatni qaytaradi, yo'q bo'lsa None."""
    return SeasonDeadline.objects.filter(season=season, type=deadline_type).first()

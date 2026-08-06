from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext as _

from apps.competitions.models import Season, SeasonScoringConfig, SeasonStatus


def create_season_with_defaults(**fields: Any) -> Season:
    """Yangi mavsum va unga bog'liq standart `SeasonScoringConfig`ni atomik yaratadi."""
    with transaction.atomic():
        season = Season.objects.create(**fields)
        SeasonScoringConfig.objects.create(season=season)
    return season


def ensure_not_archived(season: Season) -> None:
    """TZ §19: arxivlangan mavsum read-only — yozish amallari bloklanadi."""
    if season.status == SeasonStatus.ARCHIVED:
        raise ValidationError(_("This season is archived and read-only."))


def archive_season(season: Season, actor, request=None) -> Season:
    """TZ §19: mavsumni arxivlash — ma'lumotlar o'chirilmaydi, faqat read-only bo'ladi."""
    from apps.audit.services import log_action

    before = season.status
    season.status = SeasonStatus.ARCHIVED
    season.is_current = False
    season.save(update_fields=["status", "is_current", "updated_at"])
    log_action(
        actor=actor,
        action="season.archived",
        obj=season,
        before={"status": before},
        after={"status": season.status},
        request=request,
    )
    return season


def set_current(season: Season) -> Season:
    """Berilgan mavsumni joriy (`is_current=True`) deb belgilaydi.

    Boshqa mavsumlarning `is_current` bayrog'i `Season.save()` orqali avtomatik tozalanadi.
    """
    season.is_current = True
    season.save()
    return season

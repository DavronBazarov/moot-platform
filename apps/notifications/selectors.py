"""Read-side queries for notifications (TZ FR-NOT-002).

Kept separate from `services.py` (write-side: `notify_user`, `unread_count`)
per the project's views -> services -> selectors -> models layering.
"""

from __future__ import annotations

from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import F, QuerySet

from apps.notifications.models import Notification


def user_notifications(user: AbstractBaseUser) -> QuerySet[Notification]:
    """The caller's own notifications, unread first then newest first.

    `read_at` is NULL while unread; `nulls_first=True` puts those rows ahead
    of read ones regardless of the database's default NULL ordering.
    """
    return Notification.objects.filter(user=user).order_by(
        F("read_at").asc(nulls_first=True), "-created_at"
    )

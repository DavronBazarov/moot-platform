from celery import shared_task
from django.utils import timezone

from apps.content.models import NewsPost, NewsStatus


@shared_task
def publish_scheduled_news() -> int:
    """TZ FR-PUB-003: rejalashtirilgan (SCHEDULED) yangiliklarni vaqti kelganda
    avtomatik PUBLISHED holatiga o'tkazadi. Celery beat orqali davriy chaqiriladi
    (beat sozlamasi keyingi bosqichda ulanadi). Yangilangan yozuvlar sonini qaytaradi."""
    now = timezone.now()
    return NewsPost.objects.filter(status=NewsStatus.SCHEDULED, published_at__lte=now).update(
        status=NewsStatus.PUBLISHED
    )

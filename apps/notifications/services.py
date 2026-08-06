"""Yagona bildirishnoma xizmati (TZ FR-NOT-001..003).

Har bir muhim hodisa: (1) kabinet ichida Notification yozuvi, (2) EmailLog +
Celery orqali email. Email xatosi asosiy jarayonni to'xtatmaydi.
"""

from apps.notifications.models import EmailLog, Notification


def notify_user(
    user,
    subject: str,
    body: str,
    url: str = "",
    notification_type: str = "general",
) -> None:
    Notification.objects.create(
        user=user,
        type=notification_type,
        title=subject,
        message=body,
        url=url,
    )
    email_log = EmailLog.objects.create(
        recipient=user.email,
        subject=subject,
        body=body,
    )
    from apps.notifications.tasks import send_email_task

    try:
        send_email_task.delay(str(email_log.pk))
    except Exception:  # broker yotgan bo'lsa ham jarayon davom etadi
        pass


def unread_count(user) -> int:
    return Notification.objects.filter(user=user, read_at=None).count()

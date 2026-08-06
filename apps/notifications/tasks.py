"""Email yuborish fon vazifasi (TZ FR-NOT-003): Celery + retry + EmailLog."""

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_email_task(self, email_log_id: str) -> str:
    from apps.notifications.models import EmailLog, EmailStatus

    email_log = EmailLog.objects.get(pk=email_log_id)
    email_log.attempts += 1
    try:
        send_mail(
            subject=email_log.subject,
            message=email_log.body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email_log.recipient],
            fail_silently=False,
        )
    except Exception as exc:
        email_log.status = EmailStatus.FAILED
        email_log.error = str(exc)[:2000]
        email_log.save(update_fields=["attempts", "status", "error", "updated_at"])
        raise self.retry(exc=exc) from exc
    email_log.status = EmailStatus.SENT
    email_log.sent_at = timezone.now()
    email_log.error = ""
    email_log.save(update_fields=["attempts", "status", "sent_at", "error", "updated_at"])
    return "sent"

"""Chiquvchi pochtaning fon vazifalari (TZ FR-NOT-003, §22).

Yuborish so'rov ichida BAJARILMAYDI: SMTP javobini kutish POST'ni osib
qo'yardi, relay yotgan bo'lsa esa muvaffaqiyatli biznes amali 500 xatoga
aylanardi.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from smtplib import SMTPException

from celery import shared_task
from django.conf import settings
from django.template import TemplateDoesNotExist
from django.utils import timezone
from django.utils.translation import gettext as _

logger = logging.getLogger(__name__)

# Bir soatda shundan ko'p xat yiqilsa administratorga xabar beriladi.
FAILURE_ALERT_THRESHOLD = 5


@shared_task(
    bind=True,
    autoretry_for=(SMTPException, OSError),  # SMTP yotgan, DNS, TCP refused
    retry_backoff=30,  # 30 → 60 → 120 → 240 → 480 s
    retry_backoff_max=900,
    retry_jitter=True,
    max_retries=5,
    acks_late=True,  # worker o'lsa xat yo'qolmaydi
    task_time_limit=120,
)
def send_email_task(self, email_log_id: str) -> str:
    """Bitta xatni yuboradi. Matn AYNAN shu yerda render qilinadi."""
    from apps.notifications.email import deliver
    from apps.notifications.models import EmailLog, EmailStatus

    log = EmailLog.objects.filter(pk=email_log_id).select_related("user").first()
    if log is None:
        # Saqlash muddati tozalab yuborgan — qayta urinishning ma'nosi yo'q.
        return "missing"
    if log.status == EmailStatus.SENT:
        # `acks_late` vazifani qayta yetkazishi mumkin; ikki marta ketmasin.
        return "already-sent"

    log.attempts += 1
    try:
        message_id = deliver(log)
    except TemplateDoesNotExist as error:
        # Dasturchi xatosi — qayta urinish uni tuzatmaydi.
        log.status = EmailStatus.FAILED
        log.error = f"TemplateDoesNotExist: {error}"[:500]
        log.save(update_fields=["attempts", "status", "error", "updated_at"])
        logger.exception("Email template missing for log %s", log.pk)
        return "template-missing"
    except (SMTPException, OSError) as error:
        log.status = EmailStatus.FAILED
        # Faqat sinf nomi + qisqartirilgan matn: SMTP javobi ba'zan xat
        # tanasining bir qismini qaytaradi (TZ §21).
        log.error = f"{type(error).__name__}: {error}"[:500]
        log.save(update_fields=["attempts", "status", "error", "updated_at"])
        raise  # `autoretry_for` ushlaydi

    log.status = EmailStatus.SENT
    log.sent_at = timezone.now()
    log.provider_message_id = message_id[:255]
    log.error = ""
    log.save(
        update_fields=[
            "attempts",
            "status",
            "sent_at",
            "provider_message_id",
            "error",
            "updated_at",
        ]
    )
    return "sent"


@shared_task
def requeue_stale_emails() -> int:
    """Navbatga tushmay qolgan xatlarni qaytadan qo'yadi.

    Broker yotganda `queue_email` jimgina o'tib ketadi va qator `queued`
    bo'lib qoladi — uni hech kim olmaydi. Kontekst jurnalda turgani uchun
    qayta render qilish mumkin, ya'ni xat yo'qolmaydi.
    """
    from apps.notifications.email import enqueue
    from apps.notifications.models import EmailLog, EmailStatus

    # 10 daqiqa — navbat normal ishlaganda xat allaqachon ketgan bo'lardi.
    cutoff = timezone.now() - timedelta(minutes=10)
    stale = EmailLog.objects.filter(status=EmailStatus.QUEUED, created_at__lt=cutoff)
    count = 0
    for pk in stale.values_list("pk", flat=True):
        enqueue(pk)
        count += 1
    if count:
        logger.warning("Requeued %s stale emails", count)
    return count


@shared_task
def alert_failed_emails() -> int:
    """TZ §21 monitoring bandi 9 — "Email yuborish xatolari".

    Ogohlantirish ATAYLAB `email=False` bilan ketadi: agar u ham xat yuborsa,
    o'lik relay har ogohlantirish uchun yana bitta yiqilgan xat yasaydi va
    bu cheksiz davom etardi.
    """
    from apps.accounts.models import Roles, User
    from apps.notifications.models import EmailLog, EmailStatus
    from apps.notifications.services import notify_users

    since = timezone.now() - timedelta(hours=1)
    failed = EmailLog.objects.filter(status=EmailStatus.FAILED, updated_at__gte=since).count()
    if failed < FAILURE_ALERT_THRESHOLD:
        return failed

    admins = User.objects.filter(role__in=(Roles.ADMIN, Roles.SUPERADMIN), is_active=True)
    notify_users(
        list(admins),
        subject=_("Outgoing mail is failing"),
        body=_("%(count)s messages could not be delivered in the last hour.") % {"count": failed},
        url="/management/emails/",
        email=False,
    )
    logger.error("%s emails failed in the last hour", failed)
    return failed


@shared_task
def purge_email_logs() -> int:
    """`EMAIL_LOG_RETENTION_DAYS` dan eski qatorlarni o'chiradi."""
    from apps.notifications.models import EmailLog

    cutoff = timezone.now() - timedelta(days=settings.EMAIL_LOG_RETENTION_DAYS)
    # `_` moduldа gettext — uni bu yerda soya qilmaslik uchun boshqa nom.
    deleted, _per_model = EmailLog.objects.filter(created_at__lt=cutoff).delete()
    return deleted

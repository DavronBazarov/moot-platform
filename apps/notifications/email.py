"""Chiquvchi pochta — loyihada `django.core.mail` ishlatiladigan YAGONA modul.

Har bir xat ikki bosqichdan o'tadi: (1) `EmailLog` qatori, (2) Celery vazifasi.
Xat yuborilmasligi biznes amalini HECH QACHON to'xtatmaydi — broker yotgan
bo'lsa ham `approve_team()` muvaffaqiyatli tugaydi, faqat jurnal `queued`
bo'lib qoladi va uni `requeue_stale_emails` keyinroq oladi.

XAVFSIZLIK (TZ §21). `EmailLog` xat MATNINI saqlamaydi. Tasdiqlash va parol
tiklash xatlarida tirik token bor, jurnal esa `/management/emails/` da
administratorga ochiq. Shuning uchun jurnalda faqat shablon nomi va maxfiy
bo'lmagan kontekst turadi; matn yuborish paytida qayta render qilinadi va
token AYNAN o'shanda yasaladi — bazaga ham, broker payload'iga ham tushmaydi.

ANONIMLIK (CLAUDE.md invarianti 1). `render_email` faqat `log.context`,
`log.subject`, qabul qiluvchining o'z ismi va sayt sozlamalarini ko'radi.
Bu yerda `Team` yoki `Institution` ga yetib boradigan BITTA ham so'rov yo'q,
va shablonlar `log.user` dan hech narsa chiqarmaydi — aks holda hakamga
ketgan xatda jamoa nomi paydo bo'lardi va buni hech kim ko'rmasdi (xat
auditda ham, kabinetda ham ko'rinmaydi).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from email.utils import make_msgid
from typing import TYPE_CHECKING

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import translation
from django.utils.encoding import force_str
from django.utils.functional import Promise

if TYPE_CHECKING:  # pragma: no cover
    from apps.notifications.models import EmailLog

logger = logging.getLogger(__name__)

# Hodisalarning aksariyati tayyor `subject` + `body` beradi, shuning uchun
# 14 ta shablon emas, bitta umumiy shablon yetadi.
GENERIC_TEMPLATE = "emails/generic"

# Shablon -> kontekst quruvchi. Tokenli xatlar kontekstini AYNAN shu yerda,
# yuborish paytida, `EmailLog.user` dan qayta quriladi.
CONTEXT_BUILDERS: dict[str, Callable[[EmailLog], dict]] = {}

# `context` ga tasodifan tushib qolishi mumkin bo'lgan maxfiy kalitlar.
_SECRET_KEY_MARKERS = ("token", "password", "secret", "signature", "code")
_MAX_CONTEXT_VALUE = 2000


def register_context_builder(template: str):
    """Shablonga yuborish paytidagi kontekst quruvchisini biriktiradi."""

    def decorator(func: Callable[[EmailLog], dict]) -> Callable[[EmailLog], dict]:
        CONTEXT_BUILDERS[template] = func
        return func

    return decorator


def _clean_context(context: dict) -> dict:
    """Kontekstni JSON'ga yaroqli va maxfiyatsiz holga keltiradi.

    Ikki ish qiladi.

    1. **Lazy matnni yechadi.** Xabar matnlari `gettext_lazy` bilan
       yoziladi (`STATUS_NOTIFICATIONS` kabi), lazy proxy esa `JSONField` ga
       sig'maydi. Yechish AYNAN shu yerda: til baribir shu paytda muzlatiladi
       (`EmailLog.language`), ya'ni keyinroq yechish noto'g'ri tilda chiqardi.
    2. **Maxfiy kalitni tashlab yuboradi** (TZ §21) — arzon to'siq, "umumiy
       yo'l tasodifan token tashuvchiga aylanib qolmasin" degan. Tokenli
       xatlar baribir `CONTEXT_BUILDERS` orqali ketadi va ularning konteksti
       bazaga umuman yozilmaydi.
    """
    clean = {}
    for key, value in context.items():
        lowered = str(key).lower()
        if any(marker in lowered for marker in _SECRET_KEY_MARKERS):
            logger.warning("queue_email: refusing to store context key %r", key)
            continue
        if isinstance(value, Promise):
            value = force_str(value)
        if isinstance(value, str) and len(value) > _MAX_CONTEXT_VALUE:
            value = value[:_MAX_CONTEXT_VALUE]
        clean[key] = value
    return clean


def _language_for(user) -> str:
    """Qabul qiluvchining tili.

    "Yuborish paytidagi faol til" NOTO'G'RI bo'lardi: hodisalarning ko'pini
    administrator boshlaydi (`approve_team`, natijalar, biriktirish) — u paytda
    faol til administratorniki, ya'ni jamoa ruscha xat olardi.
    """
    return getattr(user, "language", "") or settings.LANGUAGE_CODE


def queue_email(
    user,
    subject: str,
    *,
    template: str = GENERIC_TEMPLATE,
    context: dict | None = None,
    notification=None,
) -> EmailLog | None:
    """Jurnal yozadi va vazifani navbatga qo'yadi. Manzil bo'lmasa — `None`."""
    from apps.notifications.models import EmailLog

    address = (getattr(user, "email", "") or "").strip()
    if not address:
        logger.warning("queue_email: user %s has no address", getattr(user, "pk", None))
        return None

    language = _language_for(user)
    # Lazy matnlar AYNAN qabul qiluvchining tilida yechiladi — chaqiruvchi
    # (ko'pincha administrator) qaysi tilda ishlayotgani ahamiyatsiz.
    with translation.override(language):
        log = EmailLog.objects.create(
            user=user,
            recipient=address,
            subject=force_str(subject)[:500],
            template=template,
            context=_clean_context(context or {}),
            language=language,
            notification=notification,
        )
    # `notify_user` ko'pincha `transaction.atomic()` ICHIDA chaqiriladi
    # (masalan `approve_team`). `on_commit` bo'lmasa worker qator commit
    # bo'lishidan oldin uni o'qishga urinadi va `DoesNotExist` beradi —
    # tashqi ko'rinishi "xatlar tasodifan ketmaydi" bo'lardi.
    transaction.on_commit(lambda: enqueue(log.pk))
    return log


def enqueue(email_log_id) -> None:
    """Vazifani navbatga qo'yadi; broker yotgan bo'lsa jarayon to'xtamaydi."""
    from apps.notifications.tasks import send_email_task

    try:
        send_email_task.delay(str(email_log_id))
    except Exception:  # noqa: BLE001 — broker yotgan bo'lishi mumkin
        # Qator `queued` bo'lib qoladi va `requeue_stale_emails` uni oladi.
        logger.exception("Could not queue email %s", email_log_id)


def render_email(log: EmailLog) -> tuple[str, str]:
    """`(text, html)` — qabul qiluvchining tilida."""
    from apps.content.models import SiteSetting

    builder = CONTEXT_BUILDERS.get(log.template)
    context = {
        **log.context,
        **(builder(log) if builder else {}),
        "subject": log.subject,
        "recipient_name": log.user.display_name if log.user else log.recipient,
        "site_url": settings.SITE_BASE_URL,
        "site_settings": SiteSetting.load(),
    }
    with translation.override(log.language):
        text = render_to_string(f"{log.template}.txt", context)
        html = render_to_string(f"{log.template}.html", context)
    return text, html


def deliver(log: EmailLog) -> str:
    """AYNAN shu yerda `django.core.mail` ishlatiladi — boshqa hech qayerda."""
    text, html = render_email(log)
    message_id = make_msgid(domain=settings.DEFAULT_FROM_EMAIL.rpartition("@")[2] or None)
    message = EmailMultiAlternatives(
        subject=log.subject,
        body=text,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[log.recipient],
        headers={
            "Message-ID": message_id,
            # Avtomatik javob (otpuskadagi "men yo'qman") qaytib kelmasin.
            "Auto-Submitted": "auto-generated",
        },
    )
    message.attach_alternative(html, "text/html")
    message.send(fail_silently=False)
    return message_id

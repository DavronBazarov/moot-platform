"""Minimal email yuborish xizmati (F10 da EmailLog/Notification bilan kengayadi).

TZ FR-NOT-001: holat o'zgarishlarida email. Xato email yuborilmasa jarayonni
to'xtatmasligi kerak — shuning uchun fail_silently ishlatiladi.
"""

from django.conf import settings
from django.core.mail import send_mail


def notify_user(user, subject: str, body: str) -> None:
    send_mail(
        subject=subject,
        message=body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=True,
    )

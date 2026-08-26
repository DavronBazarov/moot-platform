from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.email import EMAIL_MAX_LENGTH
from apps.common.models import BaseModel


class Notification(BaseModel):
    """TZ FR-NOT-002: kabinet ichidagi bildirishnoma.

    Har bir hodisa ikki kanaldan ketadi: shu yozuv va xat (`EmailLog`).
    Ikkalasini `apps.notifications.services.notify_user` BIR chaqiruvda
    yaratadi — ular alohida funksiya bo'lsa, yangi hodisa yozgan odam
    ertami-kechmi birini unutadi va buni hech kim sezmaydi.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    type = models.CharField(max_length=50, default="general")
    title = models.CharField(max_length=255)
    message = models.TextField(blank=True)
    url = models.CharField(max_length=255, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "read_at"])]

    @property
    def is_read(self) -> bool:
        return self.read_at is not None

    def __str__(self) -> str:
        # `User.__str__` orqali — bu modul `User` maydonining nomini bilmaydi.
        return f"{self.user}: {self.title}"


class EmailStatus(models.TextChoices):
    QUEUED = "queued", _("Queued")
    SENT = "sent", _("Sent")
    FAILED = "failed", _("Failed")


class EmailLog(BaseModel):
    """TZ §12.13: yuborilgan xatlar jurnali (FR-NOT-001 nazorati uchun).

    XAVFSIZLIK (TZ §21): bu yerda xat MATNI saqlanmaydi va `body` ustuni
    UMUMAN yo'q. Tasdiqlash va parol tiklash xatlarida tirik token bo'ladi,
    jurnal esa `/management/emails/` da administratorga ochiq. Shuning uchun
    jurnalda faqat shablon nomi va MAXFIY BO'LMAGAN kontekst turadi; matn
    yuborish paytida qayta render qilinadi va token o'sha payt yasaladi.
    Buni `apps/common/tests/test_security_regressions.py` qo'riqlaydi.
    """

    # `SET_NULL`: foydalanuvchi o'chirilsa ham "kimga nima ketgan" izi qoladi.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="email_logs",
    )
    # Manzil ALOHIDA saqlanadi: foydalanuvchi manzilini keyin o'zgartirsa ham
    # jurnal xat AYNAN qayerga ketganini ko'rsatishi kerak.
    recipient = models.EmailField(max_length=EMAIL_MAX_LENGTH)
    subject = models.CharField(max_length=500)
    template = models.CharField(max_length=100)
    # Maxfiy bo'lmagan kontekst (matn, havola). Tokenli xatlar uchun bu bo'sh
    # bo'ladi — ular kontekstini yuborish paytida `CONTEXT_BUILDERS` quradi.
    context = models.JSONField(default=dict, blank=True)
    # Til navbatga qo'yish paytida MUZLATILADI: xat qabul qiluvchining tilida
    # ketishi kerak, hodisani boshlagan administratorning tilida emas.
    language = models.CharField(max_length=5, choices=settings.LANGUAGES)
    status = models.CharField(
        max_length=20, choices=EmailStatus.choices, default=EmailStatus.QUEUED
    )
    attempts = models.PositiveSmallIntegerField(default=0)
    # `make_msgid()` bilan yasaladi va `Message-ID` sarlavhasiga qo'yiladi —
    # relay loglarida aynan shu xatni topish uchun.
    provider_message_id = models.CharField(max_length=255, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    # `TextField` emas, `CharField`: chegaralangan ustun qaytgan xatning
    # tanasini jimgina yutib yubora olmaydi (TZ §21).
    error = models.CharField(max_length=500, blank=True)
    # Ikki kanal invariantining isboti — testda 1:1 tekshiriladi.
    notification = models.ForeignKey(
        "notifications.Notification",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="email_logs",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["user", "-created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.recipient} — {self.subject[:50]}"

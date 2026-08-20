from django.conf import settings
from django.db import models

from apps.common.models import BaseModel


class Notification(BaseModel):
    """TZ FR-NOT-002: kabinet ichidagi bildirishnoma.

    Email loyihadan butunlay olib tashlangandan keyin bu — foydalanuvchiga
    xabar yetkazishning YAGONA kanali (`docs/tz-chetlashish.md`). Shu sababli
    hodisa yuz berganda `apps.notifications.services` orqali yozuv yaratilmasa,
    xabar hech qayerda ko'rinmaydi.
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

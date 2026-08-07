from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.accounts.managers import UserManager
from apps.common.models import UUIDModel


class Roles(models.TextChoices):
    """TZ §6: jamoa mas'ul vakili, hakam, administrator, superadministrator.

    Ochiq foydalanuvchi bazada rol sifatida saqlanmaydi (TZ §6.1).
    """

    TEAM = "team", _("Team Representative")
    JUDGE = "judge", _("Judge")
    ADMIN = "admin", _("Administrator")
    SUPERADMIN = "superadmin", _("Superadministrator")


class User(UUIDModel, AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    role = models.CharField(max_length=20, choices=Roles.choices)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    email_verified_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        ordering = ["email"]

    def __str__(self):
        return self.email

    @property
    def email_verified(self) -> bool:
        return self.email_verified_at is not None

    @property
    def is_management_staff(self) -> bool:
        """Admin panelga kira oladimi.

        Shablonlarda ko'rinishni boshqarish uchun (`{% if user.is_management_staff %}`).
        Bu HIMOYA EMAS — har bir view baribir serverda tekshiradi (TZ §18.2).
        """
        return self.is_superuser or self.role in (Roles.ADMIN, Roles.SUPERADMIN)

    @property
    def is_site_admin(self) -> bool:
        """Sayt sozlamalarini (aloqa, manzil, footer) o'zgartira oladimi.

        Sayt identifikatsiyasi kamdan-kam o'zgaradi va xatosi qimmatga tushadi —
        shuning uchun oddiy administrator emas, faqat superadministrator.
        """
        return self.is_superuser or self.role == Roles.SUPERADMIN

    def mark_email_verified(self):
        self.email_verified_at = timezone.now()
        self.save(update_fields=["email_verified_at", "updated_at"])

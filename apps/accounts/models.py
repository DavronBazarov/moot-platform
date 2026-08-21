from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.accounts.managers import UserManager
from apps.common.models import UUIDModel
from apps.common.phone import (
    PHONE_MAX_LENGTH,
    UZ_PHONE_PATTERN,
    format_uz_phone,
    uz_phone_validator,
)


class Roles(models.TextChoices):
    """TZ §6: jamoa mas'ul vakili, hakam, administrator, superadministrator.

    Ochiq foydalanuvchi bazada rol sifatida saqlanmaydi (TZ §6.1).
    """

    TEAM = "team", _("Team Representative")
    JUDGE = "judge", _("Judge")
    ADMIN = "admin", _("Administrator")
    SUPERADMIN = "superadmin", _("Superadministrator")


# Rol -> o'sha rolning ish joyi. Administratorlar bu yerda yo'q: ular boshqaruv
# paneliga ochiq saytdagi sariq chiziqdan va menyudagi "Boshqaruv" bandidan
# o'tadi, ikkinchi havola faqat takror bo'lardi.
CABINETS: dict[str, tuple[str, str]] = {
    Roles.TEAM: ("teams:dashboard", _("Team dashboard")),
    Roles.JUDGE: ("judges:dashboard", _("Judge dashboard")),
}


class User(UUIDModel, AbstractBaseUser, PermissionsMixin):
    """Foydalanuvchi identifikatori — TELEFON RAQAMI (email emas).

    TZ dan chetlashish (hujjat: `docs/tz-chetlashish.md`): FR-AUTH-001 email
    o'rniga telefon, FR-AUTH-002 (email tasdiqlash) bekor, FR-AUTH-003 parolni
    administrator tiklaydi. Telefon TASDIQLANMAYDI — SMS TZ §11 da qamrovga
    kirmaydi; ariza baribir qo'lda moderatsiyadan o'tadi.

    `max_length` ATAYLAB 32 (13 emas): `AuthenticationForm.__init__` kirish
    maydonining `maxlength` atributini AYNAN shu qiymatdan oladi, 13 bo'lsa
    `+998 90 123 45 67` (17 belgi) brauzerda yozib bo'lmas edi.
    """

    phone = models.CharField(
        _("phone number"),
        max_length=PHONE_MAX_LENGTH,
        unique=True,
        validators=[uz_phone_validator],
    )
    first_name = models.CharField(_("first name"), max_length=150, blank=True)
    last_name = models.CharField(_("last name"), max_length=150, blank=True)
    role = models.CharField(max_length=20, choices=Roles.choices)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = []

    class Meta:
        ordering = ["phone"]
        constraints = [
            # "Bazada bitta normal ko'rinish" — bu invariantni max_length emas,
            # aynan shu cheklov kafolatlaydi (ORM'ni chetlab o'tgan yozuv ham).
            models.CheckConstraint(
                condition=models.Q(phone__regex=UZ_PHONE_PATTERN),
                name="user_phone_is_normalized_uz",
            )
        ]

    def __str__(self) -> str:
        return self.phone

    def get_full_name(self) -> str:
        """`AbstractBaseUser` da yo'q — o'zimiz beramiz (django-admin ham ishlatadi)."""
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self) -> str:
        return self.first_name or self.phone

    @property
    def display_name(self) -> str:
        """Ekranda ko'rinadigan nom. Telefon — identifikator, lekin `+` bilan
        boshlangan raqam sarlavha sifatida ma'nosiz, shuning uchun F.I.Sh. ustun."""
        return self.get_full_name() or self.phone_display

    @property
    def phone_display(self) -> str:
        return format_uz_phone(self.phone)

    @property
    def cabinet(self) -> dict[str, str] | None:
        """Bu foydalanuvchining ish joyi — yoki `None`, agar u bo'lmasa.

        Vakil kirgach boradigan yagona joyi bor, lekin sayt uni hech qayerda
        nomlamas edi: yuqoridagi menyuda faqat bildirishnoma va chiqish bor,
        kirgandan keyin esa bosh sahifa ochiladi. Natijada `/team/` ga faqat
        manzilni qo'lda terib borish mumkin edi.

        Havolani ko'rsatish HIMOYA EMAS — `/team/` va `/judge/` baribir
        serverda rolni tekshiradi (TZ §18.2). Bu shunchaki yo'l ko'rsatkichi.
        """
        entry = CABINETS.get(self.role)
        if entry is None:
            return None
        name, label = entry
        return {"url": reverse(name), "label": label}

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

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.accounts.managers import UserManager
from apps.common.email import EMAIL_MAX_LENGTH, LOWERCASE_ONLY_PATTERN
from apps.common.models import UUIDModel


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
    """Foydalanuvchi identifikatori — EMAIL MANZILI (TZ FR-AUTH-001, §12.1).

    Manzil bazada DOIM butunlay kichik harflarda saqlanadi. Buni
    `user_email_is_lowercase` CheckConstraint DB darajasida kafolatlaydi,
    ya'ni ORM'ni chetlab o'tgan yozuv ham qoidani buza olmaydi.

    Nega bu muhim: `ModelBackend.authenticate()` `get_by_natural_key()` orqali
    AYNIQ moslikni qidiradi. Aralash registr saqlansa, `Foo@x.com` bilan
    ro'yxatdan o'tgan odam `foo@x.com` yozib kira olmay qolardi va sababi
    hech qayerda ko'rinmasdi. Normalizatsiya — `apps/common/email.py`.

    `email_verified_at` — FR-AUTH-002 uchun. Tasdiqlash oqimining o'zi
    (havola yuborish va tasdiqlanmaguncha ariza topshirishni to'sish) keyingi
    fazada qo'shiladi; hozircha bu maydon faqat holatni saqlaydi.
    """

    email = models.EmailField(
        _("email address"),
        max_length=EMAIL_MAX_LENGTH,
        unique=True,
    )
    email_verified_at = models.DateTimeField(_("email verified at"), null=True, blank=True)
    first_name = models.CharField(_("first name"), max_length=150, blank=True)
    last_name = models.CharField(_("last name"), max_length=150, blank=True)
    role = models.CharField(max_length=20, choices=Roles.choices)
    # Xat qabul qiluvchining tilida yuboriladi. "Yuborish paytidagi faol til"
    # NOTO'G'RI bo'lardi: hodisalarning ko'pini administrator boshlaydi
    # (`approve_team`, natijalar, biriktirish) — u paytda faol til
    # administratorniki, ya'ni jamoa ruscha xat olardi.
    language = models.CharField(
        _("interface language"),
        max_length=5,
        choices=settings.LANGUAGES,
        default=settings.LANGUAGE_CODE,
    )
    # Google hisobining barqaror identifikatori (OIDC `sub`). Gmail manzillari
    # qayta ishlatilmaydi, LEKIN Google Workspace manzilini domen
    # administratori boshqa odamga bera oladi — bizning auditoriya esa aynan
    # universitet pochtalari. `sub` bo'lmasa, qayta berilgan manzil parolsiz
    # to'liq hisob egallashga olib kelardi.
    google_sub = models.CharField(max_length=64, blank=True, db_index=True)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    # `PasswordResetForm` va `default_token_generator` xat manzilini AYNAN shu
    # atributdan oladi. `USERNAME_FIELD` bilan ustma-ust tushsa ham ataylab
    # yozilgan: ikkisi ajralib ketsa parol tiklash jimgina ishlamay qolardi.
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        ordering = ["email"]
        constraints = [
            # ATAYLAB `Q(email=Lower("email"))` emas: sof ASCII tekshiruvi
            # Python'ning `str.lower()` va PostgreSQL'ning lokalga bog'liq
            # `lower()` ini hech qachon qarama-qarshi qo'ymaydi.
            models.CheckConstraint(
                condition=models.Q(email__regex=LOWERCASE_ONLY_PATTERN),
                name="user_email_is_lowercase",
            ),
            # Bo'sh `google_sub` ko'p qatorda takrorlanadi (hali Google bilan
            # kirmaganlar), shuning uchun noyoblik faqat to'ldirilganlarga.
            models.UniqueConstraint(
                fields=["google_sub"],
                condition=~models.Q(google_sub=""),
                name="user_google_sub_is_unique_when_set",
            ),
        ]

    def __str__(self) -> str:
        return self.email

    def get_full_name(self) -> str:
        """`AbstractBaseUser` da yo'q — o'zimiz beramiz (django-admin ham ishlatadi)."""
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self) -> str:
        return self.first_name or self.email

    @property
    def display_name(self) -> str:
        """Ekranda ko'rinadigan nom — F.I.Sh., bo'lmasa manzil."""
        return self.get_full_name() or self.email

    @property
    def is_email_verified(self) -> bool:
        return self.email_verified_at is not None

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

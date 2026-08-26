"""Email manzilini yagona ko'rinishga keltirish.

Bazada manzil DOIM butunlay kichik harflarda saqlanadi — buni `User` dagi
`user_email_is_lowercase` CheckConstraint DB darajasida kafolatlaydi.
Foydalanuvchi esa xohlagan registrda yozadi.

Bu modul — YAGONA normalizatsiya nuqtasi. `UserManager`, kirish formasi,
ro'yxatdan o'tish formalari, django-axes hook'i va Google orqali kirish
AYNAN shu funksiyani chaqiradi; birortasi chaqirmasa kirish jimgina uzilib
qoladi va sababi hech qayerda ko'rinmaydi.

Nega butun manzil kichik harfga keltiriladi (RFC 5321 bo'yicha local-part
rasman registrga sezgir): `ModelBackend.authenticate()` `get_by_natural_key()`
orqali AYNIQ moslikni qidiradi. Bazada aralash registr qolsa,
`Foo@x.com` bilan ro'yxatdan o'tgan odam `foo@x.com` yozib kira olmay qolardi.
Amalda hech bir yirik provayder local-part registrini ajratmaydi, Google esa
OAuth'da manzilni kichik harfda qaytaradi.
"""

from __future__ import annotations

import unicodedata

from django.core.exceptions import ValidationError
from django.core.validators import EmailValidator
from django.utils.translation import gettext_lazy as _

# RFC 5321 chegarasi va Django `EmailField` ining o'z standarti — ikkisi bir xil.
EMAIL_MAX_LENGTH = 254

# CheckConstraint uchun: sof ASCII tekshiruvi. ATAYLAB `Q(email=Lower("email"))`
# emas — Python'ning `str.lower()` va PostgreSQL'ning lokalga bog'liq `lower()`
# i biror ekzotik belgida kelishmay qolsa, cheklov ilova allaqachon
# normallashtirilgan deb hisoblagan qatorni rad etardi.
LOWERCASE_ONLY_PATTERN = r"^[^A-Z]*$"

INVALID_EMAIL_MESSAGE = _("Enter a valid email address, for example name@example.com.")

_validate_email = EmailValidator(message=INVALID_EMAIL_MESSAGE, code="invalid_email")


def normalize_email(raw: str | None) -> str:
    """Xom kirishni `name@example.com` ko'rinishiga keltiradi, aks holda ValidationError.

    Quyidagilarning HAMMASI `alice@example.com` beradi:
        "alice@example.com"    "Alice@Example.com"     "ALICE@EXAMPLE.COM"
        "  alice@example.com " "alice@Example.COM"
    Rad etiladi: "", "alice", "alice@", "@example.com", "a@b@c.com",
    254 belgidan uzun manzil.

    `alice+moot@example.com` TEGILMAYDI: plus-address ba'zi provayderlarda
    alohida pochta qutisi, uni kesish begona odamning manzilini yasagan bo'lardi.

    NFKC birinchi bajariladi (Django'ning o'z `UsernameField` i ham shunday):
    ligatura va homoglif bilan ko'zga aynan bir xil ko'rinadigan ikkinchi
    hisob ochib bo'lmasin.

    `.lower()`, `.casefold()` EMAS: `casefold` `ß` ni `ss` ga aylantiradi,
    ya'ni manzilni boshqa manzilga o'zgartirib yuborardi.
    """
    text = unicodedata.normalize("NFKC", str(raw or "")).strip().lower()
    if not text:
        raise ValidationError(INVALID_EMAIL_MESSAGE, code="invalid_email")
    # Uzunlik tekshiruvi validatordan OLDIN: aks holda 300 belgilik satr
    # ustunga sig'may, xato boshqa joyda va boshqa matn bilan chiqardi.
    if len(text) > EMAIL_MAX_LENGTH:
        raise ValidationError(INVALID_EMAIL_MESSAGE, code="invalid_email")
    _validate_email(text)
    return text

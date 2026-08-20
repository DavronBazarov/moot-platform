"""O'zbekiston telefon raqamini yagona ko'rinishga keltirish.

Bazada raqam DOIM `+998XXXXXXXXX` ko'rinishida saqlanadi (13 belgi) — buni
`User` dagi CheckConstraint DB darajasida kafolatlaydi. Foydalanuvchi esa
xohlagan odatiy ko'rinishda yozadi.

Bu modul — YAGONA normalizatsiya nuqtasi. `UserManager`, kirish formasi,
ro'yxatdan o'tish formalari va django-axes hook'i AYNAN shu funksiyani
chaqiradi; birortasi chaqirmasa kirish jimgina uzilib qoladi.
"""

from __future__ import annotations

import re

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.utils.deconstruct import deconstructible
from django.utils.translation import gettext_lazy as _

# Saqlanadigan ko'rinish 13 belgi ("+998" + 9 raqam), lekin maydon 32 —
# foydalanuvchi probel/defis bilan yozgan xom qiymat ham formaga sig'ishi
# kerak (`AuthenticationForm` widget'ning `maxlength` ini model maydonidan
# oladi). Qat'iy ko'rinishni `UzPhoneValidator` + CheckConstraint ushlaydi.
PHONE_MAX_LENGTH = 32
UZ_PHONE_PATTERN = r"^\+998\d{9}$"

INVALID_PHONE_MESSAGE = _("Enter an Uzbek phone number, for example +998 90 123 45 67.")


@deconstructible
class UzPhoneValidator(RegexValidator):
    """Migratsiyaga `apps.common.phone.UzPhoneValidator()` bo'lib yoziladi —
    matn o'zgarsa ham yangi migratsiya talab qilmaydi."""

    regex = UZ_PHONE_PATTERN
    message = INVALID_PHONE_MESSAGE
    code = "invalid_phone"


uz_phone_validator = UzPhoneValidator()

_NON_DIGITS = re.compile(r"\D")


def normalize_uz_phone(raw: str | None) -> str:
    """Xom kirishni `+998XXXXXXXXX` ga keltiradi, aks holda ValidationError.

    Quyidagilarning HAMMASI `+998901234567` beradi:
        "901234567"            "90 123 45 67"          "90-123-45-67"
        "(90) 123 45 67"       "998901234567"          "998 90 123 45 67"
        "+998901234567"        "+998 90 123-45-67"     "8 90 123 45 67"
        "00998901234567"       "  +998 90 123 45 67  "
    Rad etiladi: "", "abc", "12345", "+7 701 123 45 67", "0901234567".
    """
    digits = _NON_DIGITS.sub("", str(raw or ""))
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 12 and digits.startswith("998"):
        national = digits[3:]
    elif len(digits) == 10 and digits.startswith("8"):
        national = digits[1:]
    elif len(digits) == 9:
        national = digits
    else:
        raise ValidationError(INVALID_PHONE_MESSAGE, code="invalid_phone")
    if national.startswith("0"):
        raise ValidationError(INVALID_PHONE_MESSAGE, code="invalid_phone")
    return f"+998{national}"


def format_uz_phone(value: str | None) -> str:
    """Ekranda ko'rsatish uchun: `+998901234567` → `+998 90 123 45 67`."""
    if not value or not re.match(UZ_PHONE_PATTERN, value):
        return value or ""
    return f"{value[:4]} {value[4:6]} {value[6:9]} {value[9:11]} {value[11:13]}"

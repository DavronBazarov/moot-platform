"""`apps.common.phone` — loyihadagi yagona normalizatsiya nuqtasining testlari.

Bu funksiyani kirish formasi, ro'yxatdan o'tish formalari, `UserManager` va
django-axes hook'i chaqiradi: shu yerdagi har bir qabul/rad qilingan format
bevosita "kim tizimga kira oladi" degan savolga javob beradi.
"""

import pytest
from django.core.exceptions import ValidationError

from apps.common.phone import (
    INVALID_PHONE_MESSAGE,
    PHONE_MAX_LENGTH,
    UZ_PHONE_PATTERN,
    UzPhoneValidator,
    format_uz_phone,
    group_uz_national,
    normalize_uz_phone,
    uz_national_digits,
)

NORMALIZED = "+998901234567"


@pytest.mark.parametrize(
    "raw",
    [
        "901234567",
        "90 123 45 67",
        "90-123-45-67",
        "(90) 123 45 67",
        "998901234567",
        "998 90 123 45 67",
        "+998901234567",
        "+998 90 123-45-67",
        "8 90 123 45 67",
        "8901234567",
        "00998901234567",
        "  +998 90 123 45 67  ",
        "+998(90)123.45.67",
    ],
)
def test_accepted_formats_normalize_to_single_form(raw):
    assert normalize_uz_phone(raw) == NORMALIZED


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        None,
        "abc",
        "12345",
        "+7 701 123 45 67",  # Rossiya/Qozog'iston — bu fazada qabul qilinmaydi
        "+996 555 123 456",  # Qirg'iziston
        "0901234567",  # milliy raqam 0 bilan boshlanmaydi
        "090123456",  # 9 belgi, lekin 0 bilan
        "9012345678",  # 10 belgi, 8 bilan boshlanmaydi
        "99890123456",  # 11 belgi
        "9989012345678",  # 13 belgi
        "+998 90 123 45 6",  # bitta raqam yetishmaydi
    ],
)
def test_rejected_formats_raise_validation_error(raw):
    with pytest.raises(ValidationError) as exc:
        normalize_uz_phone(raw)
    assert exc.value.code == "invalid_phone"


def test_rejection_uses_the_single_shared_message():
    """Xato matni yagona — foydalanuvchi har joyda bir xil ko'rsatma oladi."""
    with pytest.raises(ValidationError) as exc:
        normalize_uz_phone("nonsense")
    assert exc.value.messages == [str(INVALID_PHONE_MESSAGE)]


def test_normalize_is_idempotent():
    assert normalize_uz_phone(normalize_uz_phone("90 123 45 67")) == NORMALIZED


def test_different_input_formats_collapse_to_one_value():
    """axes bloklashi shu xossaga tayanadi (apps/accounts/auth_hooks.py)."""
    variants = {"901234567", "+998901234567", "998 90 123 45 67", "+998-90-123-45-67"}
    assert {normalize_uz_phone(v) for v in variants} == {NORMALIZED}


def test_format_uz_phone_groups_digits():
    assert format_uz_phone(NORMALIZED) == "+998 90 123 45 67"


@pytest.mark.parametrize("value", ["", None, "901234567", "not a phone"])
def test_format_uz_phone_returns_input_when_not_normalized(value):
    """Ekranda ko'rsatish hech qachon xato bermaydi — xom qiymat o'zi qaytadi."""
    assert format_uz_phone(value) == (value or "")


def test_formatted_value_survives_a_round_trip():
    assert normalize_uz_phone(format_uz_phone(NORMALIZED)) == NORMALIZED


def test_validator_accepts_normalized_and_rejects_raw():
    validator = UzPhoneValidator()
    validator(NORMALIZED)  # xato bermasligi kerak
    with pytest.raises(ValidationError) as exc:
        validator("90 123 45 67")
    assert exc.value.code == "invalid_phone"


def test_validator_deconstructs_without_arguments():
    """Migratsiyaga `apps.common.phone.UzPhoneValidator()` bo'lib tushadi —
    xato matni o'zgarsa yangi migratsiya talab qilinmaydi."""
    path, args, kwargs = UzPhoneValidator().deconstruct()
    assert path == "apps.common.phone.UzPhoneValidator"
    assert (args, kwargs) == ((), {})


def test_max_length_fits_the_longest_human_format():
    """`AuthenticationForm` widget `maxlength` ini model maydonidan oladi —
    uzunlik kichik bo'lsa foydalanuvchi probelli raqamni YOZA OLMAYDI."""
    assert PHONE_MAX_LENGTH >= len("+998 90 123 45 67")


def test_pattern_matches_only_the_stored_form():
    import re

    assert re.match(UZ_PHONE_PATTERN, NORMALIZED)
    assert not re.match(UZ_PHONE_PATTERN, "998901234567")


# -- Ko'rsatish yordamchilari (vidjet va maska uchun) --------------------------
#
# `uz_national_digits` — `normalize_uz_phone` ning AYNAN o'sha shartlari, lekin
# xato bermaydi: u faqat KO'RSATISHGA qaror qiladi. Shu ikkisi bir-biridan
# ajralib ketsa maydon ekranda bir narsani ko'rsatib, serverga boshqasini
# yuborardi. `static/js/uz-phone.js` dagi `nationalDigits()` ham shu funksiya
# — brauzerda test qilinmagani uchun mantiq shu yerda qulflanadi.


@pytest.mark.parametrize(
    "raw",
    [
        "901234567",
        "90 123 45 67",
        "90-123-45-67",
        "(90) 123 45 67",
        "998901234567",
        "998 90 123 45 67",
        "+998901234567",
        "+998 90 123-45-67",
        "8 90 123 45 67",
        "8901234567",
        "00998901234567",
        "  +998 90 123 45 67  ",
        "+998(90)123.45.67",
    ],
)
def test_national_digits_strips_every_accepted_country_prefix(raw):
    """Maydonda faqat 9 ta milliy raqam turadi — qanday yozilganidan qat'i nazar."""
    assert uz_national_digits(raw) == "901234567"


def test_national_digits_leaves_a_nine_digit_number_alone():
    """`998 12 34 56` — operator kodi 99 bilan haqiqiy milliy raqam, mamlakat
    kodi emas. Uni kesish raqamni jimgina buzardi."""
    assert uz_national_digits("998123456") == "998123456"
    assert normalize_uz_phone("998123456") == "+998998123456"


def test_national_digits_invents_nothing_for_a_foreign_number():
    """Xorijiy raqam kesilmaydi ham, guruhlanmaydi ham — server uni rad etadi
    (`test_registration_ui.py` shu xulqni himoyalaydi)."""
    assert uz_national_digits("+7 701 123 45 67") == "77011234567"
    with pytest.raises(ValidationError):
        normalize_uz_phone("+7 701 123 45 67")


@pytest.mark.parametrize("raw", ["", "   ", None, "abc"])
def test_national_digits_never_raises(raw):
    assert uz_national_digits(raw) == ""


def test_group_splits_exactly_nine_digits():
    assert group_uz_national("901234567") == "90 123 45 67"


@pytest.mark.parametrize("digits", ["", "9012", "9012345678", "abc"])
def test_group_returns_unreadable_input_unchanged(digits):
    """Vidjet o'zi o'qiy olmagan qiymatga ko'rinish o'ylab topmaydi."""
    assert group_uz_national(digits) == digits


def test_grouped_national_number_still_normalizes():
    """Ekranda ko'rsatilgan ko'rinish qaytib kelganda ham o'sha raqam bo'ladi."""
    assert normalize_uz_phone(group_uz_national(uz_national_digits(NORMALIZED))) == NORMALIZED

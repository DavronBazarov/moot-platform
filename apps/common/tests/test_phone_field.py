"""`apps.common.form_fields` — telefon maydoni va uning vidjeti.

Bu yerda ikki narsa tekshiriladi:

1. **Ko'rsatish yordamchilari** (`uz_national_digits`, `group_uz_national`) —
   ular `normalize_uz_phone` bilan AYNAN bir xil shartlarga bo'ysunishi shart.
   Ajralib ketsa, brauzerdagi maska serverdan boshqacha o'ylay boshlaydi:
   eng yomon holda xorijiy raqam jimgina soxta O'zbekiston raqamiga aylanadi.
2. **`UzPhoneField`** — forma qaysi ko'rinishda yozilganidan qat'i nazar
   `+998XXXXXXXXX` qaytarishi, va vidjet `+998` ni maydonning ICHIGA
   qo'ymasligi (aks holda foydalanuvchi uni o'chira olardi).

JS bu yerda tekshirilmaydi (loyihada JS test runner'i yo'q), lekin saqlanadigan
qiymatga qaror qiladigan yarmi — `uz_national_digits` — shu yerda to'liq
qoplangan; `static/js/uz-phone.js` dagi `nationalDigits()` aynan shuning
ko'chirmasi.
"""

import pytest
from django.core.exceptions import ValidationError
from django.forms import CharField, Form
from django.utils import translation

from apps.common.form_fields import PHONE_PLACEHOLDER, UzPhoneField, UzPhoneInput
from apps.common.phone import INVALID_PHONE_MESSAGE, group_uz_national, uz_national_digits

NORMALIZED = "+998901234567"
NATIONAL = "901234567"
GROUPED = "90 123 45 67"
PREFIX_SPAN = '<span class="phone-prefix" aria-hidden="true">+998</span>'

# `test_phone.py` dagi qabul qilinadigan yozuvlar ro'yxati bilan bir xil —
# ikkalasi bitta raqamning bir xil to'plamini tasvirlaydi.
ACCEPTED_SPELLINGS = [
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
]


class PhoneForm(Form):
    """Vidjetni yakka holda ko'rish uchun eng kichik forma."""

    phone = UzPhoneField(label="Phone number")


class PhoneHelpForm(Form):
    """`help_text` bilan — Django o'zi qo'yadigan `aria-describedby` uchun."""

    phone = UzPhoneField(label="Phone number", help_text="We only call about the schedule.")


# ── Ko'rsatish yordamchilari ────────────────────────────────────────────────


@pytest.mark.parametrize("raw", ACCEPTED_SPELLINGS)
def test_national_digits_strips_every_accepted_prefix(raw):
    assert uz_national_digits(raw) == NATIONAL


def test_national_digits_keeps_nine_digits_starting_with_998():
    """`998 12 34 56` — operator kodi 99 bilan haqiqiy milliy raqam.

    Uni "mamlakat kodi" deb kesish raqamni buzardi; `normalize_uz_phone` ham
    9 xonalini o'zgartirmasdan qabul qiladi.
    """
    assert uz_national_digits("998123456") == "998123456"


def test_national_digits_never_invents_or_truncates():
    """Xorijiy raqam qisqartirilmaydi — server uni rad eta olishi kerak.

    Agar bu yerda 9 raqamgacha kesilsa, `+7 701 123 45 67` server nazarida
    to'la haqiqiy O'zbekiston raqamiga aylanib qolardi.
    """
    assert uz_national_digits("+7 701 123 45 67") == "77011234567"


@pytest.mark.parametrize("raw", ["", None, "   ", "abc"])
def test_national_digits_on_empty_or_garbage(raw):
    assert uz_national_digits(raw) == ""


@pytest.mark.parametrize(
    ("digits", "expected"),
    [
        (NATIONAL, GROUPED),
        ("9012", "9012"),  # to'liq emas — o'ylab topilmaydi
        ("abc", "abc"),  # raqam emas — tegilmaydi
        ("77011234567", "77011234567"),  # 9 dan uzun — tegilmaydi
        ("", ""),
    ],
)
def test_group_only_touches_a_complete_national_number(digits, expected):
    assert group_uz_national(digits) == expected


# ── Maydon: tozalash ────────────────────────────────────────────────────────


@pytest.mark.parametrize("raw", ACCEPTED_SPELLINGS)
def test_field_normalizes_every_accepted_spelling(raw):
    assert UzPhoneField().clean(raw) == NORMALIZED


def test_optional_field_accepts_empty():
    """Jamoa va murabbiy raqami ixtiyoriy — bo'sh qiymat xato bermasin."""
    assert UzPhoneField(required=False).clean("") == ""


@pytest.mark.parametrize("raw", ["0901234567", "+7 701 123 45 67", "12345", "abc"])
def test_field_rejects_unreadable_numbers(raw):
    with pytest.raises(ValidationError) as error:
        UzPhoneField().clean(raw)
    assert error.value.code == "invalid_phone"
    assert error.value.messages == [str(INVALID_PHONE_MESSAGE)]


def test_field_reports_no_change_for_the_same_number_spelled_differently():
    """Ekrandagi `90 123 45 67` bazadagi `+998901234567` bilan bir xil raqam.

    Aks holda hech narsa tahrirlanmagan forma ham "o'zgargan" deb hisoblanardi.
    """
    assert UzPhoneField().has_changed(NORMALIZED, GROUPED) is False


# ── Vidjet: prefiks maydondan tashqarida ────────────────────────────────────


def test_widget_template_is_found():
    """`render_to_string` yo'lini qulflaydi.

    Vidjet `template_name` ISHLATMAYDI: forma renderer'i faqat app'lar ichidagi
    `templates/` kataloglarini ko'radi va ularning ro'yxatini keshlaydi.
    Loyihada bunday katalog yo'q — shuning uchun o'rov oddiy loyiha shabloni.
    """
    html = str(PhoneForm()["phone"])
    assert 'class="phone-field"' in html
    assert "<input" in html


def test_country_code_is_not_part_of_the_value():
    """Talabning o'zagi: `+998` ni o'chirib bo'lmaydi, chunki u `value` emas."""
    html = str(PhoneForm(initial={"phone": NORMALIZED})["phone"])
    assert f'value="{GROUPED}"' in html
    assert 'value="+998' not in html
    # Ko'rinadigan prefiks — aynan bitta, o'ram ichida
    assert html.count(PREFIX_SPAN) == 1


@pytest.mark.parametrize(
    ("submitted", "expected_value"),
    [
        ("90 12", "90 12"),  # to'liq emas
        ("+998 90 12", "+998 90 12"),  # prefiks bilan, lekin to'liq emas
        ("+7 701 123 45 67", "+7 701 123 45 67"),  # xorijiy
    ],
)
def test_rejected_value_is_echoed_back_unchanged(submitted, expected_value):
    """Yozilgani yo'qolmasin — odam nimani tuzatishini ko'rishi kerak.

    Maska ham aynan shunday yo'l tutadi, ya'ni JS bor va yo'q holatda ekran
    bir xil ko'rinadi.
    """
    html = str(PhoneForm(data={"phone": submitted})["phone"])
    assert f'value="{expected_value}"' in html


def test_widget_attributes():
    html = str(PhoneForm()["phone"])
    assert 'type="tel"' in html
    assert 'inputmode="numeric"' in html
    # Mamlakat kodi alohida chizilgani uchun to'ldirish tokeni "tel" emas
    assert 'autocomplete="tel-national"' in html
    assert "data-uz-phone" in html
    assert f'placeholder="{PHONE_PLACEHOLDER}"' in html
    assert 'class="input input-phone"' in html


def test_extra_widget_attrs_do_not_lose_the_defaults():
    """`UzPhoneInput(attrs={"autofocus": True})` — kirish formasidagi holat."""
    html = str(UzPhoneInput(attrs={"autofocus": True}).render("phone", ""))
    assert "autofocus" in html
    assert 'class="input input-phone"' in html


# ── Qulaylik (a11y) ─────────────────────────────────────────────────────────


def test_prefix_is_announced_as_text_not_as_a_symbol():
    """Ko'rinadigan `+998` yashiriladi, ma'nosi esa gap bilan aytiladi.

    Aks holda ekran o'quvchisi label bilan qiymat orasiga kontekstsiz
    "плюс девять девять восемь" ni suqib kirardi.
    """
    html = str(PhoneForm()["phone"])
    assert PREFIX_SPAN in html
    assert 'id="id_phone_country"' in html
    assert "Country code +998 is already filled in." in html


def test_input_points_at_both_the_hint_and_the_error_slot():
    html = str(PhoneForm()["phone"])
    described = html.split('aria-describedby="')[1].split('"')[0].split()
    assert "id_phone_country" in described
    # Mavjud bo'lmagan id ARIA bo'yicha e'tiborsiz qoldiriladi, shuning uchun
    # xatosiz formada ham xavfsiz.
    assert "id_phone_error" in described


def test_django_own_describedby_is_kept_in_front():
    """`help_text` bog'lanishi yo'qolmasin — biznikilar ORQAGA qo'shiladi."""
    html = str(PhoneHelpForm()["phone"])
    described = html.split('aria-describedby="')[1].split('"')[0].split()
    assert described[0] == "id_phone_helptext"
    assert described[-2:] == ["id_phone_error", "id_phone_country"]


def test_rendering_twice_gives_the_same_html():
    """`render()` kontekstni ikki marta quradi — id'lar ikkilanmasin."""
    field = PhoneForm()["phone"]
    assert str(field) == str(field)


def test_message_for_the_browser_is_translated():
    """`setCustomValidity()` matni faol tilda chiqsin (lazy satr)."""
    with translation.override("ru"):
        html = str(PhoneForm()["phone"])
        assert str(INVALID_PHONE_MESSAGE) in html
    assert "Введите" not in str(PhoneForm()["phone"])


def test_label_still_points_at_the_input():
    """O'ram `id` ni o'zgartirmaydi — `<label for>` buzilmasin."""
    assert PhoneForm()["phone"].id_for_label == "id_phone"


def test_field_is_a_charfield_so_forms_may_swap_it_in():
    """`Meta.field_classes` bilan almashtirish uchun shart."""
    assert issubclass(UzPhoneField, CharField)

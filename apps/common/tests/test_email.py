"""`apps.common.email` — loyihadagi yagona normalizatsiya nuqtasining testlari.

Bu funksiyani kirish formasi, ro'yxatdan o'tish formalari, `UserManager`,
django-axes hook'i va Google orqali kirish chaqiradi: shu yerdagi har bir
qabul/rad qilingan yozuv bevosita "kim tizimga kira oladi" degan savolga
javob beradi.
"""

import pytest
from django.core.exceptions import ValidationError

from apps.common.email import EMAIL_MAX_LENGTH, INVALID_EMAIL_MESSAGE, normalize_email

NORMALIZED = "alice@example.com"

# Bitta manzilning barcha yozuvlari. `test_email_field.py` shu ro'yxatni
# aynan qayta ishlatadi — ikkalasi bitta manzilni tasvirlaydi.
ACCEPTED_SPELLINGS = [
    "alice@example.com",
    "Alice@example.com",
    "alice@Example.com",
    "ALICE@EXAMPLE.COM",
    "AlIcE@eXaMpLe.CoM",
    "  alice@example.com  ",
    "\talice@example.com\n",
]


@pytest.mark.parametrize("raw", ACCEPTED_SPELLINGS)
def test_every_spelling_of_one_address_normalizes_to_one_value(raw):
    """Registr va atrofdagi probel hisobni ikkiga bo'lib yubormasligi kerak."""
    assert normalize_email(raw) == NORMALIZED


def test_normalize_lowercases_the_local_part_too():
    """Django'ning `BaseUserManager.normalize_email` i FAQAT domenni tushiradi.

    Shuning uchun u ishlatilmaydi: local-part aralash qolsa
    `ModelBackend.get_by_natural_key()` aniq moslikni topa olmaydi.
    """
    assert normalize_email("Foo.Bar@Example.COM") == "foo.bar@example.com"


def test_normalize_keeps_plus_addressing():
    """Plus-address ba'zi provayderlarda ALOHIDA pochta qutisi.

    Uni kesish begona odamning manzilini yasagan bo'lardi.
    """
    assert normalize_email("alice+moot@example.com") == "alice+moot@example.com"


def test_normalize_keeps_dots_in_the_local_part():
    """Nuqta faqat Gmail'da e'tiborsiz. Universitet domenida `a.b@` va `ab@` —
    ikki xil odam, ularni birlashtirish begona hisobni ochib berardi."""
    assert normalize_email("a.b@tsul.uz") == "a.b@tsul.uz"


def test_normalize_applies_nfkc():
    """Ligatura bilan ko'zga aynan bir xil ko'rinadigan ikkinchi hisob
    ochib bo'lmasin: `ﬃ` (U+FB03) → `ffi`."""
    assert normalize_email("oﬃce@example.com") == "office@example.com"


def test_normalize_is_idempotent():
    assert normalize_email(normalize_email("Alice@Example.com")) == NORMALIZED


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        None,
        "alice",
        "alice@",
        "@example.com",
        "a@b@c.com",
        "alice example.com",
        "alice@exa mple.com",
    ],
)
def test_normalize_rejects_unreadable_values(raw):
    with pytest.raises(ValidationError) as error:
        normalize_email(raw)
    assert error.value.code == "invalid_email"


def test_normalize_rejects_a_value_longer_than_the_column():
    """Uzunlik validatordan OLDIN tekshiriladi — aks holda xato ustunga
    yozishda, boshqa matn bilan chiqardi."""
    local = "a" * (EMAIL_MAX_LENGTH - len("@example.com") + 1)
    with pytest.raises(ValidationError):
        normalize_email(f"{local}@example.com")


def test_a_value_exactly_at_the_limit_is_accepted():
    local = "a" * (EMAIL_MAX_LENGTH - len("@example.com"))
    value = f"{local}@example.com"
    assert len(value) == EMAIL_MAX_LENGTH
    assert normalize_email(value) == value


def test_rejection_uses_the_single_shared_message():
    """Xato matni bitta joydan keladi: forma, menejer va hook bir xil gapiradi."""
    with pytest.raises(ValidationError) as error:
        normalize_email("not-an-email")
    assert error.value.messages == [str(INVALID_EMAIL_MESSAGE)]

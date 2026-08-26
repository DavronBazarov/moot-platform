"""Test yordamchilari: noyob va oldindan bashorat qilinadigan telefon raqamlari.

`User.phone` — noyob, majburiy va DB `CheckConstraint` bilan `+998XXXXXXXXX`
ko'rinishiga majburlangan. Shuning uchun testda qo'lda yozilgan raqam
ertami-kechmi boshqa testdagi raqam bilan to'qnashadi yoki cheklovni buzadi.
Butun to'plam foydalanuvchi raqamini AYNAN shu moduldan oladi.

Operator prefiksi rolni ko'rsatadi — yiqilgan testning chiqishida raqamga
qarab kim ekanini darrov bilish uchun:

    90 — jamoa vakili (va umumiy holat)   93 — hakam
    94 — jamoa a'zosi (talaba)            95 — administrator
"""

from __future__ import annotations

from itertools import count

# Butun to'plamda bir xil test paroli — `AUTH_PASSWORD_VALIDATORS` dan o'tadi
# (uzun, raqamsiz emas va foydalanuvchi raqamiga o'xshamaydi).
TEST_PASSWORD = "correct-horse-battery"  # noqa: S105

REP_PREFIX = "90"
JUDGE_PREFIX = "93"
MEMBER_PREFIX = "94"
ADMIN_PREFIX = "95"

# Avtomatik raqamlar 5 000 000 dan boshlanadi. Bir necha test fayli raqamni
# hali ham qo'lda yozadi (`+998900000001`, `+998901234567`, `+998931112233` —
# hammasi 5 000 000 dan kichik indeks), shu bo'linish tufayli avtomatik va
# qo'lda raqamlar bir-birining ustiga tushib `IntegrityError` bera olmaydi.
# Hisoblagich butun sessiya bo'ylab yagona: prefiks bir xil bo'lganda ham
# ikkita `next_phone()` hech qachon bir xil raqam qaytarmaydi.
AUTO_INDEX_BASE = 5_000_000
_counter = count(AUTO_INDEX_BASE)


def phone(index: int, prefix: str = REP_PREFIX) -> str:
    """Deterministik raqam: `phone(3)` -> `'+998900000003'`.

    Test ichida AYNAN shu raqam kerak bo'lganda ishlatiladi (masalan qidiruv
    natijasini tekshirish). Indeks `AUTO_INDEX_BASE` dan kichik bo'lsa
    `next_phone()` bilan hech qachon to'qnashmaydi.
    """
    return f"+998{prefix}{index:07d}"


def next_phone(prefix: str = REP_PREFIX) -> str:
    """Har chaqiruvda noyob raqam — indeks ahamiyatsiz bo'lgan joylar uchun."""
    return phone(next(_counter), prefix)


def member_phone() -> str:
    """Jamoa a'zosi uchun noyob raqam.

    FR-TEAM-005 ("bir talaba — bir jamoada") aynan `TeamMember.phone` bo'yicha
    tekshiriladi, ya'ni ikki jamoaga bir xil raqam yozilsa test o'zi
    yaratmoqchi bo'lgan holatni emas, dublikat xatosini sinaydi.
    """
    return next_phone(MEMBER_PREFIX)


ROLE_PREFIXES = {"judge": JUDGE_PREFIX, "admin": ADMIN_PREFIX, "superadmin": ADMIN_PREFIX}


def phone_for_role(role: str) -> str:
    """Rolga mos prefiksli noyob raqam — rolni parametr sifatida oladigan yordamchilar uchun."""
    return next_phone(ROLE_PREFIXES.get(str(role), REP_PREFIX))


# ── Email manzillari ────────────────────────────────────────────────────────
# `User.email` — noyob, majburiy va DB CheckConstraint bilan kichik harfga
# majburlangan. Rol lokal qismda SO'Z bilan yoziladi (operator prefiksi bilan
# kodlanmaydi): yiqilgan testning chiqishida manzilga qarab kim ekani darrov
# ko'rinadi.
#
# `example.test` — RFC 6761 bo'yicha ZAXIRALANGAN domen: u hech qachon hal
# bo'lmaydi, ya'ni test tasodifan ham haqiqiy manzilga xat yubora olmaydi.
EMAIL_DOMAIN = "example.test"

REP_ROLE = "rep"
JUDGE_ROLE = "judge"
MEMBER_ROLE = "member"
ADMIN_ROLE = "admin"

# Hisoblagich telefonникi bilan UMUMIY: bir testda ikkalasi ishlatilsa ham
# indekslar takrorlanmaydi va xato tashxisi chalkashmaydi.


def email(index: int, role: str = REP_ROLE) -> str:
    """Deterministik manzil: `email(3)` -> `'rep0000003@example.test'`.

    Test ichida AYNAN shu manzil kerak bo'lganda ishlatiladi (masalan qidiruv
    natijasini tekshirish). Indeks `AUTO_INDEX_BASE` dan kichik bo'lsa
    `next_email()` bilan hech qachon to'qnashmaydi.
    """
    return f"{role}{index:07d}@{EMAIL_DOMAIN}"


def next_email(role: str = REP_ROLE) -> str:
    """Har chaqiruvda noyob manzil — indeks ahamiyatsiz bo'lgan joylar uchun."""
    return email(next(_counter), role)


def member_email() -> str:
    """Jamoa a'zosi uchun noyob manzil.

    FR-TEAM-005 ("bir talaba — bir jamoada") aynan `TeamMember.email` bo'yicha
    tekshiriladi, ya'ni ikki jamoaga bir xil manzil yozilsa test o'zi
    yaratmoqchi bo'lgan holatni emas, dublikat xatosini sinaydi.
    """
    return next_email(MEMBER_ROLE)


ROLE_TAGS = {"judge": JUDGE_ROLE, "admin": ADMIN_ROLE, "superadmin": ADMIN_ROLE}


def email_for_role(role: str) -> str:
    """Rolga mos teglangan noyob manzil — rolni parametr sifatida oladigan joylar uchun."""
    return next_email(ROLE_TAGS.get(str(role), REP_ROLE))

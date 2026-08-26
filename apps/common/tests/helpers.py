"""Test yordamchilari: noyob va oldindan bashorat qilinadigan email manzillari.

`User.email` — noyob, majburiy va DB `CheckConstraint` bilan kichik harfga
majburlangan. Shuning uchun testda qo'lda yozilgan manzil ertami-kechmi
boshqa testdagi manzil bilan to'qnashadi yoki cheklovni buzadi.
Butun to'plam foydalanuvchi manzilini AYNAN shu moduldan oladi.

Rol lokal qismda SO'Z bilan yoziladi — yiqilgan testning chiqishida manzilga
qarab kim ekanini darrov bilish uchun:

    rep…    — jamoa vakili (va umumiy holat)   judge…  — hakam
    member… — jamoa a'zosi (talaba)            admin…  — administrator

Domen `example.test` — RFC 6761 bo'yicha ZAXIRALANGAN: u hech qachon hal
bo'lmaydi, ya'ni test tasodifan ham haqiqiy manzilga xat yubora olmaydi.
"""

from __future__ import annotations

from itertools import count

# Butun to'plamda bir xil test paroli — `AUTH_PASSWORD_VALIDATORS` dan o'tadi
# (uzun, faqat raqamdan iborat emas va foydalanuvchi manziliga o'xshamaydi).
TEST_PASSWORD = "correct-horse-battery"  # noqa: S105

# Avtomatik indekslar 5 000 000 dan boshlanadi. Bir necha test fayli manzilni
# hali ham qo'lda yozadi (`rep0000001@example.test` kabi — hammasi 5 000 000
# dan kichik indeks), shu bo'linish tufayli avtomatik va qo'lda manzillar
# bir-birining ustiga tushib `IntegrityError` bera olmaydi.
AUTO_INDEX_BASE = 5_000_000
_counter = count(AUTO_INDEX_BASE)


EMAIL_DOMAIN = "example.test"

REP_ROLE = "rep"
JUDGE_ROLE = "judge"
MEMBER_ROLE = "member"
ADMIN_ROLE = "admin"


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

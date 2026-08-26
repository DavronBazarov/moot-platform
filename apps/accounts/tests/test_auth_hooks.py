"""django-axes hook'i — bloklashni chetlab o'tishning oldini oladi.

axes urinishlarni forma maydonining XOM qiymati bo'yicha sanaydi, manzilni esa
o'nlab ko'rinishda yozish mumkin: `Foo@X.TEST`, `foo@x.test`, `  foo@x.test  `
— hammasi BITTA hisob. Normallashtirmasa hujumchi har bir yozuv uchun alohida
`AXES_FAILURE_LIMIT` urinish olardi; registr erkin o'zgargani uchun bunday
yozuvlar soni amalda cheksiz, ya'ni bloklash umuman ishlamay qolardi.
"""

from django.test import RequestFactory

from apps.accounts.auth_hooks import axes_username
from apps.common.tests.helpers import JUDGE_ROLE, email

ADDRESS = email(1)
OTHER_ADDRESS = email(1, JUDGE_ROLE)


def _post(data):
    return RequestFactory().post("/accounts/login/", data)


def test_every_spelling_of_one_address_is_one_lockout_key():
    """Blokirovka hisoblagichi yagona kalitga tushadi."""
    variants = [
        ADDRESS,
        ADDRESS.upper(),
        ADDRESS.capitalize(),
        f"  {ADDRESS}  ",
        f"\t{ADDRESS.upper()}\n",
    ]
    keys = {axes_username(_post({}), {"username": variant}) for variant in variants}
    assert keys == {ADDRESS}


def test_credentials_take_priority():
    """Backend qaysi qiymat bilan tekshirsa, blok ham o'shaniki bo'ladi."""
    request = _post({"username": OTHER_ADDRESS})
    assert axes_username(request, {"username": ADDRESS.capitalize()}) == ADDRESS


def test_falls_back_to_post_data():
    """Backend credentials'siz chaqirilganda ham kalit yo'qolmaydi."""
    assert axes_username(_post({"username": ADDRESS.upper()}), None) == ADDRESS


def test_unparseable_input_still_produces_a_key():
    """Bo'sh kalit qaytsa blokirovka amalda ishlamay qolardi; registr esa bitta
    yozuvni ikkita kalitga bo'lib yuborardi."""
    assert axes_username(_post({}), {"username": "  NOT-AN-ADDRESS  "}) == "not-an-address"


def test_missing_username_gives_an_empty_key():
    assert axes_username(_post({}), {}) == ""


def test_long_garbage_is_lowercased_and_truncated():
    """`AccessAttempt.username` maydoni cheklangan — uzun axlat yozuvni buzmasin."""
    key = axes_username(_post({}), {"username": "X" * 500})
    assert key == "x" * 150

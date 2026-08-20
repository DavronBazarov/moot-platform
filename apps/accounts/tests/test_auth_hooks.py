"""django-axes hook'i — bloklashni chetlab o'tishning oldini oladi.

axes urinishlarni foydalanuvchi nomi bo'yicha sanaydi. Telefon o'nlab
ko'rinishda yozilgani uchun normallashtirmasa hujumchi `901234567`,
`+998901234567`, `998 90 123 45 67` … variantlarini almashtirib bitta
akkauntga cheklovdan bir necha baravar ko'p urinish qila olardi.
"""

from django.test import RequestFactory

from apps.accounts.auth_hooks import axes_username


def _post(data):
    return RequestFactory().post("/accounts/login/", data)


def test_all_written_forms_count_as_one_account():
    """Blokirovka hisoblagichi yagona kalitga tushadi."""
    variants = ["901234567", "+998901234567", "998 90 123 45 67", "+998-90-123-45-67"]
    keys = {axes_username(_post({}), {"username": v}) for v in variants}
    assert keys == {"+998901234567"}


def test_credentials_take_priority():
    request = _post({"username": "+998931111111"})
    assert axes_username(request, {"username": "90 123 45 67"}) == "+998901234567"


def test_falls_back_to_post_data():
    """Backend credentials'siz chaqirilganda ham kalit yo'qolmaydi."""
    assert axes_username(_post({"username": "90 123 45 67"}), None) == "+998901234567"


def test_invalid_input_still_produces_a_key():
    """Bo'sh kalit qaytsa blokirovka amalda ishlamay qolardi."""
    assert axes_username(_post({}), {"username": "  not-a-phone  "}) == "not-a-phone"


def test_missing_username_gives_an_empty_key():
    assert axes_username(_post({}), {}) == ""


def test_long_garbage_is_truncated():
    """`AccessAttempt.username` maydoni 255 belgi — uzun axlat yozuvni buzmasin."""
    assert len(axes_username(_post({}), {"username": "x" * 500})) == 150

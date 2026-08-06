"""Butun test to'plami uchun umumiy fixture'lar."""

import pytest
from django.conf import settings
from django.utils import translation


@pytest.fixture(autouse=True)
def _reset_active_language():
    """Har test asosiy tilda boshlanishini kafolatlaydi.

    `LocaleMiddleware` faol tilni thread'da qoldiradi va uni qaytarib
    o'chirmaydi. Shu sababli til cookie'si bilan so'rov yuborgan test o'zidan
    keyingi testlarga tilni "yuqtirib" ketardi — ular sahifani boshqa tilda
    render qilib, ingliz matniga qilingan assert'lar tushunarsiz yiqilardi.
    """
    translation.activate(settings.LANGUAGE_CODE)
    yield
    translation.activate(settings.LANGUAGE_CODE)

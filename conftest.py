"""Butun test to'plami uchun umumiy fixture'lar."""

import pytest
from django.conf import settings
from django.utils import translation

from apps.common.tests.helpers import (
    ADMIN_PREFIX,
    JUDGE_PREFIX,
    REP_PREFIX,
    TEST_PASSWORD,
    next_phone,
)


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


@pytest.fixture
def make_user(db):
    """Foydalanuvchi yaratishning yagona nuqtasi — raqamni o'zi topadi.

    Identifikator email emas, telefon: u noyob va DB cheklovi bilan
    `+998XXXXXXXXX` ko'rinishiga majburlangan. Har bir test o'zi raqam
    o'ylab topsa, ular ertami-kechmi to'qnashadi — shuning uchun raqam
    `apps.common.tests.helpers` dagi hisoblagichdan olinadi.
    """
    from apps.accounts.models import Roles, User

    prefixes = {
        Roles.JUDGE: JUDGE_PREFIX,
        Roles.ADMIN: ADMIN_PREFIX,
        Roles.SUPERADMIN: ADMIN_PREFIX,
    }

    def _make(role=Roles.TEAM, phone=None, password=TEST_PASSWORD, **extra):
        return User.objects.create_user(
            phone=phone or next_phone(prefixes.get(role, REP_PREFIX)),
            password=password,
            role=role,
            **extra,
        )

    return _make

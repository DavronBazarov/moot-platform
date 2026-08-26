"""Butun test to'plami uchun umumiy fixture'lar."""

import pytest
from django.conf import settings
from django.utils import translation

from apps.common.tests.helpers import (
    ADMIN_ROLE,
    JUDGE_ROLE,
    REP_ROLE,
    TEST_PASSWORD,
    next_email,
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
    """Foydalanuvchi yaratishning yagona nuqtasi — manzilni o'zi topadi.

    Identifikator — email: u noyob va DB cheklovi bilan kichik harfga
    majburlangan. Har bir test o'zi manzil o'ylab topsa, ular ertami-kechmi
    to'qnashadi — shuning uchun manzil `apps.common.tests.helpers` dagi
    hisoblagichdan olinadi.

    Hisob STANDART holda TASDIQLANGAN (`email_verified_at` to'ldirilgan).
    Aks holda ariza topshirish to'sig'i (FR-AUTH-002) butun to'plamni
    yiqitardi, holbuki testlarning aksariyati tasdiqlashni umuman
    sinamaydi. Tasdiqlanmagan holat kerak bo'lsa: `make_user(verified=False)`.
    """
    from django.utils import timezone

    from apps.accounts.models import Roles, User

    tags = {
        Roles.JUDGE: JUDGE_ROLE,
        Roles.ADMIN: ADMIN_ROLE,
        Roles.SUPERADMIN: ADMIN_ROLE,
    }

    def _make(role=Roles.TEAM, email=None, password=TEST_PASSWORD, verified=True, **extra):
        extra.setdefault("email_verified_at", timezone.now() if verified else None)
        return User.objects.create_user(
            email=email or next_email(tags.get(role, REP_ROLE)),
            password=password,
            role=role,
            **extra,
        )

    return _make

"""Google OAuth 2.0 — faqat protokol qismi (Django modellariga bog'liq emas).

NEGA KUTUBXONA QO'SHILMADI. `django-allauth` 4 ta model va migratsiya, o'zining
`EmailAddress` jadvali (bizning `User.email` + `email_verified_at` bilan
raqobatlashadi), o'zining login/signup shablonlari (uch tilga va dizayn
tizimiga qayta moslash kerak) va django-axes yonida yana bitta autentifikatsiya
backend'ini olib keladi. `social-auth-app-django` esa standart holda
`access_token` ni bazaga yozadi — TZ §21 ga zid. Bizga esa ularning
mashinasidan hech biri kerak emas: biz **hech qachon hisob ochmaymiz, rol
so'ramaymiz va token saqlamaymiz**. Shuning uchun oqim standart kutubxona
bilan yozilgan va loyihaning third-party ro'yxati `["axes"]` bo'lib qoladi.

NEGA `id_token` LOKAL TEKSHIRILMAYDI. RS256 ni lokal tekshirish JWKS'ni
yuklab olish va JWT kutubxonasini (`PyJWT[crypto]` → kompilyatsiyali
`cryptography`) talab qiladi — biz oddiy so'rov bilan bila oladigan faktni
qayta hisoblash uchun. `id_token` ni tekshirmasdan ochish esa OIDC Core
§3.1.3.7 bo'yicha ruxsat etilgan (token endpoint bilan bevosita TLS ulanish),
lekin "biz JWT ni ochamiz va ishonamiz" degan qator har qanday kelajakdagi
xavfsizlik ko'rigida to'g'ri savol tug'diradi. Shuning uchun **userinfo
endpoint** chaqiriladi: bitta qo'shimcha so'rov, nol bog'liqlik.

CSP HAM O'ZGARMAYDI: bu oqim Google JS ni yuklamaydi, iframe ishlatmaydi va
avatar tortmaydi. Buni "yaxshilab" One Tap vidjetiga aylantirish CSP ni ham,
CLAUDE.md dagi SPA taqiqini ham buzadi.
"""

from __future__ import annotations

import json
import logging
import secrets
import urllib.parse
import urllib.request

from django.conf import settings

logger = logging.getLogger(__name__)

AUTHORIZATION_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
# noqa sababi: ruff nomdagi "TOKEN" so'zini ko'rib buni qattiq yozilgan
# parol deb hisoblaydi. Bu — Google'ning ochiq endpoint manzili.
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"  # noqa: S105
# `tokeninfo?id_token=` ATAYLAB ishlatilmaydi — u hujjatlarda debug endpoint
# deb ataladi va alohida cheklovga ega.
USERINFO_ENDPOINT = "https://openidconnect.googleapis.com/v1/userinfo"

# `profile` SO'RALMAYDI: hisob allaqachon mavjud, ism yoki rasm kerak emas —
# eng kichik ruxsat. Ikkalasi ham "sensitive" emas, ya'ni Google'ning
# tekshiruv jarayoni talab qilinmaydi.
SCOPE = "openid email"

HTTP_TIMEOUT = 10  # sekund
STATE_MAX_AGE = 600  # sekund — 10 daqiqa


class OAuthError(Exception):
    """Google bilan muloqotda kutilmagan javob."""


def is_configured() -> bool:
    """Rekvizit yo'q bo'lsa tugma ham, manzil ham umuman bo'lmaydi."""
    return bool(settings.GOOGLE_OAUTH_CLIENT_ID and settings.GOOGLE_OAUTH_CLIENT_SECRET)


def new_state() -> str:
    """CSRF himoyasi: bir martalik, taxmin qilib bo'lmaydigan qiymat."""
    return secrets.token_urlsafe(32)


def authorization_url(state: str, redirect_uri: str) -> str:
    params = {
        "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": SCOPE,
        "state": state,
        # Refresh token so'ralmaydi — biz hech narsa saqlamaymiz.
        "access_type": "online",
        # Bir nechta Google hisobi bor odam qaysi biri bilan kirishini tanlasin.
        "prompt": "select_account",
    }
    return f"{AUTHORIZATION_ENDPOINT}?{urllib.parse.urlencode(params)}"


def _request_json(url: str, *, data: bytes | None = None, headers: dict | None = None) -> dict:
    """HTTPS so'rov va JSON javob.

    Ruff S310 (`suspicious-url-open-usage`) shu yerda yonadi va u to'g'ri
    savol beradi: `urlopen` ga foydalanuvchi bergan manzil tushsa, u `file://`
    yoki ichki tarmoq manzilini ocha olardi. Bu yerda manzil — modul
    konstantasi, va sxema quyida ALOHIDA tekshiriladi, ya'ni `noqa` bahona
    emas, tekshirilgan invariant.

    TLS: Python 3.13 da `urlopen` `ssl.create_default_context()` ni ishlatadi,
    ya'ni sertifikat tizim CA to'plamiga qarab tekshiriladi (Dockerfile
    Debian asosida — `ca-certificates` mavjud).
    """
    if not url.startswith("https://"):
        raise OAuthError("refusing a non-HTTPS OAuth endpoint")
    request = urllib.request.Request(url, data=data, headers=headers or {})  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:  # noqa: S310
            return json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError) as error:
        # Xato matnida `code` yoki token bo'lishi mumkin — logga faqat sinf
        # nomi tushadi (TZ §21).
        logger.warning("Google OAuth request failed: %s", type(error).__name__)
        raise OAuthError("could not reach Google") from error


def exchange_code(code: str, redirect_uri: str) -> dict:
    """Avtorizatsiya kodini access token'ga almashtiradi."""
    payload = urllib.parse.urlencode(
        {
            "code": code,
            "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
            "client_secret": settings.GOOGLE_OAUTH_CLIENT_SECRET,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
    ).encode("utf-8")
    return _request_json(
        TOKEN_ENDPOINT,
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )


def fetch_userinfo(access_token: str) -> dict:
    """`{"sub", "email", "email_verified"}` — `openid email` qamrovi uchun."""
    return _request_json(
        USERINFO_ENDPOINT,
        headers={"Authorization": f"Bearer {access_token}"},
    )

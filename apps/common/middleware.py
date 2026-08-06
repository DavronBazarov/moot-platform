"""Sodda per-IP rate limiting (TZ §18.7).

Login himoyasi django-axes'da; bu middleware qolgan sezgir POST endpointlarni
va sertifikat tekshirish sahifasini qamrab oladi. Limitlar cache (Redis) da.
"""

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import translate_url
from django.utils.translation import gettext as _
from django.utils.translation.trans_real import get_language_from_path

# path prefiksi → (maksimal so'rov, oyna soniyalarda) — faqat POST uchun
POST_LIMITS: dict[str, tuple[int, int]] = {
    "/register/": (10, 3600),
    "/accounts/password-reset/": (5, 3600),
    "/team/questions/": (20, 3600),
    "/team/memorandums/": (30, 3600),
    "/team/appeals/": (10, 3600),
}
# GET uchun (ochiq qidiruv endpointi)
GET_LIMITS: dict[str, tuple[int, int]] = {
    "/certificates/verify/": (60, 600),
}


class RateLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        limits = (
            POST_LIMITS
            if request.method == "POST"
            else (GET_LIMITS if request.method == "GET" else {})
        )
        for prefix, (max_requests, window) in limits.items():
            if request.path.startswith(prefix):
                ip = request.META.get("REMOTE_ADDR", "unknown")
                key = f"ratelimit:{prefix}:{request.method}:{ip}"
                try:
                    count = cache.get_or_set(key, 0, timeout=window)
                    count = cache.incr(key)
                except Exception:  # cache yotgan bo'lsa bloklamaymiz
                    break
                if count > max_requests:
                    return HttpResponse(
                        _("Too many requests. Please try again later."),
                        status=429,
                        content_type="text/plain",
                    )
                break
        return self.get_response(request)


class PreferredLanguageRedirectMiddleware:
    """Tanlangan tilni prefikssiz manzillarda ham saqlab qoladi.

    `i18n_patterns(prefix_default_language=False)` bilan `/` va `/case/` kabi
    prefikssiz manzillar Django tomonidan HAR DOIM asosiy til (uz) deb
    hisoblanadi — `LocaleMiddleware` bu holatda cookie'ga qaramaydi
    (`django/middleware/locale.py`: `if not language_from_path and
    i18n_patterns_used and not prefixed_default_language: language =
    settings.LANGUAGE_CODE`).

    Natijada ru/en tanlagan foydalanuvchi logotipni bosishi yoki tizimga
    kirgandan keyin `/` ga tushishi bilan yana o'zbekchaga qaytardi.
    Bu middleware shunday so'rovlarni `/<til>/...` ga yo'naltiradi, uz uchun esa
    manzillar prefikssiz va toza qoladi.
    """

    # i18n_patterns dan tashqaridagi manzillar — tegilmaydi
    EXEMPT_PREFIXES = ("/i18n/", "/healthz/", "/django-admin/", "/static/")

    def __init__(self, get_response):
        self.get_response = get_response

    def _should_redirect(self, request) -> str | None:
        if request.method not in ("GET", "HEAD"):
            return None
        path = request.path_info
        if path.startswith(self.EXEMPT_PREFIXES):
            return None
        # `/media/` — ochiq "Media" sahifasi, `/media/<fayl>` — yuklangan fayl.
        # Fayl manzilini tarjima qilsak 404 bo'ladi, shuning uchun chetlab o'tamiz.
        if path.startswith("/media/") and len(path) > len("/media/"):
            return None
        if get_language_from_path(path) is not None:
            return None  # allaqachon prefiksli
        language = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME)
        if not language or language == settings.LANGUAGE_CODE:
            return None
        if language not in dict(settings.LANGUAGES):
            return None
        target = translate_url(request.get_full_path(), language)
        return target if target != request.get_full_path() else None

    def __call__(self, request):
        target = self._should_redirect(request)
        if target:
            return redirect(target)
        return self.get_response(request)

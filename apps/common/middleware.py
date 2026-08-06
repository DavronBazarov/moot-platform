"""Sodda per-IP rate limiting (TZ §18.7).

Login himoyasi django-axes'da; bu middleware qolgan sezgir POST endpointlarni
va sertifikat tekshirish sahifasini qamrab oladi. Limitlar cache (Redis) da.
"""

from django.core.cache import cache
from django.http import HttpResponse
from django.utils.translation import gettext as _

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

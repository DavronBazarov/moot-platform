"""Google orqali kirish — ikkita view (TZ da yo'q, `docs/tz-chetlashish.md` §4).

Manzillar `i18n_patterns` dan TASHQARIDA turadi va bu majburiy: Google
`redirect_uri` ni belgima-belgi solishtiradi, `i18n_patterns` ichida esa
`reverse()` ruscha foydalanuvchi uchun `/ru/accounts/google/callback/`
qaytarardi va har muhit uchun uchta manzilni ro'yxatdan o'tkazish kerak
bo'lardi.

Ular ALOHIDA namespace'da (`google_oauth`), `accounts` da emas: bitta
`app_name` ni ikki marta ulash mumkin emas — `URLResolver` faqat birinchisini
ko'radi va `accounts:login` JIMGINA yo'qoladi.
"""

from __future__ import annotations

import logging
import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views import View

from apps.accounts import oauth, services

logger = logging.getLogger(__name__)

SESSION_KEY = "google_oauth"


def _redirect_uri(request: HttpRequest) -> str:
    """Google'ga aytiladigan qaytish manzili — har doim aynan bir xil satr."""
    return request.build_absolute_uri(reverse("google_oauth:callback"))


def _preferred_language(request: HttpRequest) -> str:
    """Foydalanuvchining tili — cookie'dan, `get_language()` dan EMAS.

    Bu manzillar `i18n_patterns` dan tashqarida, `prefix_default_language`
    esa `False`. Django'ning `LocaleMiddleware` i aynan shu holatda tilni
    MAJBURAN `settings.LANGUAGE_CODE` ga qaytaradi (prefikssiz manzil
    ta'rifi bo'yicha "asosiy til" degani), ya'ni `get_language()` bu yerda
    har doim `uz` beradi va ruscha foydalanuvchi ingliz/o'zbek xabari bilan
    qaytarilardi. Loyihaning o'z til manbai — `moot_language` cookie'si.
    """
    language = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME, "")
    supported = {code for code, _label in settings.LANGUAGES}
    return language if language in supported else settings.LANGUAGE_CODE


class GoogleLoginStartView(View):
    """`POST /accounts/google/start/` — Google'ga yo'naltiradi.

    ATAYLAB POST, GET emas: GET bo'lsa istalgan sahifadagi `<img src>` uni
    chaqira olardi (login-CSRF) va rate limitni yeb qo'yardi. POST esa
    `CsrfViewMiddleware` himoyasi bilan keladi, tugma esa baribir forma.
    """

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        if not oauth.is_configured():
            # Rekvizit yo'q — tugma ham render qilinmaydi, ya'ni bu yerga
            # faqat manzilni qo'lda tergan odam keladi.
            raise Http404
        if request.user.is_authenticated:
            return redirect(settings.LOGIN_REDIRECT_URL)

        state = oauth.new_state()
        next_url = request.POST.get("next", "")
        if not url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            next_url = ""
        request.session[SESSION_KEY] = {
            "state": state,
            "created_at": timezone.now().isoformat(),
            # Callback prefikssiz keladi — foydalanuvchini o'z tiliga
            # qaytarish uchun tilni shu yerda eslab qolamiz.
            "language": _preferred_language(request),
            "next": next_url,
        }
        return redirect(oauth.authorization_url(state, _redirect_uri(request)))


class GoogleCallbackView(View):
    """`GET /accounts/google/callback/` — Google qaytaradigan manzil.

    Har bir chiqish yo'li kirish sahifasiga qaytadi va sabab `messages` da
    ko'rinadi. Sessiyadagi `state` HAR QANDAY natijada o'chiriladi: u bir
    martalik, ya'ni qaytarilgan `code` ni takroran ishlatib bo'lmaydi.
    """

    def get(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        if not oauth.is_configured():
            raise Http404

        stored = request.session.pop(SESSION_KEY, None) or {}
        language = stored.get("language") or _preferred_language(request)
        translation.activate(language)

        if request.user.is_authenticated:
            return redirect(settings.LOGIN_REDIRECT_URL)

        error = request.GET.get("error")
        if error:
            if error == "access_denied":
                messages.info(request, _("Google sign-in was cancelled."))
            else:
                logger.info("Google returned an error: %s", error)
                messages.error(
                    request,
                    _(
                        "Google sign-in failed. Please sign in with your password "
                        "or try again later."
                    ),
                )
            return redirect("accounts:login")

        if not self._state_is_valid(stored, request.GET.get("state", "")):
            messages.error(request, _("The sign-in request expired. Please start again."))
            return redirect("accounts:login")

        code = request.GET.get("code", "")
        if not code:
            messages.error(request, _("Could not reach Google. Please try again later."))
            return redirect("accounts:login")

        try:
            tokens = oauth.exchange_code(code, _redirect_uri(request))
            userinfo = oauth.fetch_userinfo(tokens.get("access_token", ""))
        except oauth.OAuthError:
            messages.error(request, _("Could not reach Google. Please try again later."))
            return redirect("accounts:login")

        email = (userinfo.get("email") or "").strip()
        google_sub = (userinfo.get("sub") or "").strip()
        if not email or not google_sub:
            messages.error(request, _("Could not reach Google. Please try again later."))
            return redirect("accounts:login")

        if not userinfo.get("email_verified"):
            # Google o'zi tasdiqlamagan manzilga ishonib bo'lmaydi: aks holda
            # begona manzilni Google hisobiga ulab, o'sha hisobga kirib
            # olish mumkin bo'lardi.
            messages.error(
                request,
                _(
                    "This Google account's email address is not confirmed. "
                    "Please sign in with your password."
                ),
            )
            return redirect("accounts:login")

        try:
            user = services.sign_in_with_google(email, google_sub, request=request)
        except services.GoogleSignInRefused as refusal:
            messages.error(request, refusal.message)
            return redirect("accounts:login")

        # `backend=` majburiy: loyihada ikkita backend sozlangan
        # (axes + ModelBackend), `login()` esa qaysi birini yozishni
        # o'zi tanlay olmaydi.
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        # Parol bilan kirgandagi AYNAN o'sha xabar — ikki yo'l bir-biridan
        # farq qilmasligi kerak.
        messages.success(request, _("Signed in."))

        target = stored.get("next") or services.post_verify_redirect(user)
        return redirect(target)

    @staticmethod
    def _state_is_valid(stored: dict, received: str) -> bool:
        expected = stored.get("state") or ""
        if not expected or not received:
            return False
        # `compare_digest` — vaqt bo'yicha hujumga qarshi.
        if not secrets.compare_digest(expected, received):
            logger.warning("Google OAuth state mismatch")
            return False
        created = stored.get("created_at") or ""
        try:
            age = (timezone.now() - timezone.datetime.fromisoformat(created)).total_seconds()
        except (TypeError, ValueError):
            return False
        return 0 <= age <= oauth.STATE_MAX_AGE

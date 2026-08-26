"""HTTP views for the accounts app (TZ FR-AUTH-001, 002, 003).

Login, logout, self-service password change, email confirmation and the
mail-based password reset. Everything with a rule in it — confirming an
address, moving an address, clearing a lockout — is delegated to
`apps.accounts.services`; the classes below only turn requests into responses.

Every route here lives INSIDE `i18n_patterns` (see `config/urls.py`), so the
links that go out by mail already carry `/ru/` or `/en/` for a recipient who
reads in one of those languages, and land without a redirect.
"""

from typing import Any

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView as DjangoLoginView
from django.contrib.auth.views import LogoutView as DjangoLogoutView
from django.contrib.auth.views import PasswordChangeDoneView as DjangoPasswordChangeDoneView
from django.contrib.auth.views import PasswordChangeView as DjangoPasswordChangeView
from django.contrib.auth.views import PasswordResetCompleteView as DjangoPasswordResetCompleteView
from django.contrib.auth.views import PasswordResetConfirmView as DjangoPasswordResetConfirmView
from django.contrib.auth.views import PasswordResetDoneView as DjangoPasswordResetDoneView
from django.contrib.auth.views import PasswordResetView as DjangoPasswordResetView
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import TemplateView

from apps.accounts import services
from apps.accounts.forms import (
    EmailAuthenticationForm,
    EmailChangeForm,
    EmailPasswordResetForm,
    StyledPasswordChangeForm,
    StyledSetPasswordForm,
)
from apps.accounts.tokens import email_verification_token, password_reset_token


class LoginView(DjangoLoginView):
    template_name = "accounts/login.html"
    authentication_form = EmailAuthenticationForm
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        """Google tugmasi faqat rekvizit sozlangan bo'lsa chiziladi.

        Kontekst protsessori EMAS: bu bayroq butun saytda emas, AYNAN shu
        bitta sahifada kerak, protsessor esa har so'rovda ishlab turardi.
        """
        from apps.accounts import oauth

        context = super().get_context_data(**kwargs)
        context["google_login_enabled"] = oauth.is_configured()
        return context

    def get_default_redirect_url(self) -> str:
        """Kirgan odamni o'z ishiga tushiradi, bosh sahifaga emas.

        `LOGIN_REDIRECT_URL` bitta manzil beradi, lekin rollar har xil joyga
        boradi: vakil `/team/` ga, hakam `/judge/` ga. Bosh sahifada esa
        ularning ishiga havola yo'q edi.

        `?next=` baribir ustun turadi — `get_success_url()` avval o'shani
        so'raydi — shuning uchun bu faqat menyudan kirganda hal qiladi.
        """
        cabinet = getattr(self.request.user, "cabinet", None)
        return cabinet["url"] if cabinet else super().get_default_redirect_url()

    def form_valid(self, form):
        """Kirish sessiya holatini o'zgartiradi — tasdiqni xabar bilan aytamiz.

        Django'ning o'z `auth/views.py` fayli `messages` ni umuman ishlatmaydi,
        shuning uchun bu takroriy xabar emas.

        Xato yo'lida ATAYLAB xabar qo'shilmaydi: sabab forma non-field xatosi
        sifatida sahifada ko'rsatiladi va u "manzil yoki parol noto'g'ri" deb
        umumlashtirilgan — qaysi biri xato ekanini ochib bermaymiz.
        """
        response = super().form_valid(form)
        messages.success(self.request, _("Signed in."))
        return response


class LogoutView(DjangoLogoutView):
    def post(self, request, *args, **kwargs):
        """Chiqishni tasdiqlaydi.

        Xabar `super().post()` dan KEYIN qo'shiladi: `auth_logout()` sessiyani
        to'liq tozalaydi, undan oldin qo'yilgan xabar yo'qolib ketardi.
        """
        response = super().post(request, *args, **kwargs)
        messages.success(request, _("Signed out."))
        return response


class PasswordChangeView(DjangoPasswordChangeView):
    """`/accounts/password/` — a signed-in user changes their own password.

    `PasswordChangeView` requires the current password and, via
    `update_session_auth_hash`, keeps the caller signed in afterwards. It is the
    only self-service path left now that mail-based reset is gone, so every role
    needs it — access control is just "must be logged in".
    """

    template_name = "accounts/password_change_form.html"
    form_class = StyledPasswordChangeForm
    success_url = reverse_lazy("accounts:password-change-done")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, _("Password changed."))
        return response

    def form_invalid(self, form):
        # Sabablar maydonlar yonida ko'rinadi — bu yerda faqat umumiy ogohlantirish,
        # parol qiymatlari xabarga HECH QACHON tushmaydi.
        messages.error(
            self.request, _("Could not change the password. Please correct the errors below.")
        )
        return super().form_invalid(form)


class PasswordChangeDoneView(DjangoPasswordChangeDoneView):
    template_name = "accounts/password_change_done.html"


# -- Email confirmation (FR-AUTH-002) -----------------------------------------

VERIFY_STATUS_TEMPLATE = "accounts/email_verify_status.html"


class EmailVerifyStatusView(LoginRequiredMixin, TemplateView):
    """`/accounts/verify/` — "is my address confirmed, and what can I do about it".

    Sign-in is required, and that is what keeps the resend endpoint safe: an
    anonymous "send me the link again" form would answer differently for a
    registered and an unregistered address, which is an enumeration oracle on
    a public page.
    """

    template_name = VERIFY_STATUS_TEMPLATE

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context.setdefault("form", EmailChangeForm(user=self.request.user))
        return context


class EmailVerifyResendView(LoginRequiredMixin, View):
    """`POST /accounts/verify/resend/` — send the confirmation link again.

    Rate-limited to five an hour per IP by `RateLimitMiddleware`; without that
    the endpoint is a way to have our relay deliver mail to somebody else's
    inbox on demand.
    """

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if request.user.is_email_verified:
            messages.info(request, _("Your email address is already confirmed."))
        else:
            services.send_verification_email(request.user, request=request)
            messages.success(
                request,
                _("Confirmation link sent to %(email)s.") % {"email": request.user.email},
            )
        return redirect("accounts:verify-email-status")


class EmailChangeView(LoginRequiredMixin, View):
    """`POST /accounts/verify/change/` — move the account to another address.

    This is the way back for somebody who mistyped their own address at
    sign-up: they are inside their cabinet, so they can correct it themselves
    instead of writing to the Organizing Committee.
    """

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = EmailChangeForm(request.user, request.POST)
        if not form.is_valid():
            messages.error(request, _("The email address was not changed."))
            return render(request, VERIFY_STATUS_TEMPLATE, {"form": form}, status=400)
        try:
            services.change_email(
                request.user, form.cleaned_data["email"], actor=request.user, request=request
            )
        except ValidationError as error:
            # The form already rejects the same reasons; this is the service
            # layer having the last word (two accounts could have raced).
            for message in error.messages:
                messages.error(request, message)
            return render(request, VERIFY_STATUS_TEMPLATE, {"form": form}, status=400)
        messages.success(
            request,
            _("Email address updated. A confirmation link is on its way to %(email)s.")
            % {"email": request.user.email},
        )
        return redirect("accounts:verify-email-status")


class EmailVerifyView(View):
    """`/accounts/verify/<uidb64>/<token>/` — the link from the mail.

    Deliberately open to anonymous visitors: people open mail on a phone that
    is not signed in, and demanding a login first would strand the link behind
    a form the person came here to avoid.
    """

    def get(self, request: HttpRequest, uidb64: str, token: str) -> HttpResponse:
        user = services.user_from_uidb64(uidb64)
        if user is not None and email_verification_token.check_token(user, token):
            services.mark_email_verified(user, source=services.SOURCE_LINK, request=request)
            messages.success(request, _("Your email address has been confirmed."))
            return redirect(services.post_verify_redirect(user))
        if user is not None and user.is_email_verified:
            # The token stops matching the moment the address is confirmed, so
            # a second click lands here. That is success repeated, not failure:
            # showing "invalid link" would make a person who did everything
            # right believe something is broken.
            messages.info(request, _("Your email address is already confirmed."))
            return redirect(services.post_verify_redirect(user))
        return render(request, "accounts/email_verify_invalid.html")


# -- Self-service password reset (FR-AUTH-003) ---------------------------------


class PasswordResetView(DjangoPasswordResetView):
    """`/accounts/password/reset/` — anonymous, public, mail-sending.

    Because it is all three at once it is rate-limited (five an hour per IP);
    the entry must sit BEFORE `/accounts/password/` in `POST_LIMITS`, since
    the middleware stops at the first matching prefix.
    """

    # No `messages` call anywhere in this class on purpose: the confirmation
    # page has to read identically whether or not the account exists.
    template_name = "accounts/password_reset_form.html"
    form_class = EmailPasswordResetForm
    success_url = reverse_lazy("accounts:password-reset-done")
    # `EmailPasswordResetForm.save()` mints the token itself, so this is never
    # read today. It is stated anyway: if that override is ever dropped, the
    # base class would silently fall back to Django's own generator and every
    # emitted link would be refused by the confirm view.
    token_generator = password_reset_token


class PasswordResetDoneView(DjangoPasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"


class PasswordResetConfirmView(DjangoPasswordResetConfirmView):
    """`/accounts/password/reset/<uidb64>/<token>/` — choose the new password.

    `post_reset_login` stays off: signing somebody in as a side effect of
    opening a link means a link alone is enough to hold a session.
    """

    template_name = "accounts/password_reset_confirm.html"
    form_class = StyledSetPasswordForm
    token_generator = password_reset_token
    success_url = reverse_lazy("accounts:password-reset-complete")
    post_reset_login = False

    def form_valid(self, form: StyledSetPasswordForm) -> HttpResponse:
        response = super().form_valid(form)
        user = form.user
        # Somebody who forgot their password has almost always tripped the
        # five-attempt lockout on the way here. Without this they type the
        # brand-new password and are still refused for fifteen minutes.
        services.clear_lockout(user)
        # Opening a link that was mailed to the address IS proof of control of
        # the mailbox — the same proof the confirmation link asks for.
        services.mark_email_verified(
            user, source=services.SOURCE_PASSWORD_RESET, request=self.request
        )
        return response


class PasswordResetCompleteView(DjangoPasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"

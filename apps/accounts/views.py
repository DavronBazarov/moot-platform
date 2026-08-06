"""HTTP views for the accounts app: login, logout, email verification, password
reset (TZ FR-AUTH-001..003). Business logic lives in `apps.accounts.services`.
"""

from django.contrib import messages
from django.contrib.auth.views import LoginView as DjangoLoginView
from django.contrib.auth.views import LogoutView as DjangoLogoutView
from django.contrib.auth.views import PasswordResetCompleteView as DjangoPasswordResetCompleteView
from django.contrib.auth.views import PasswordResetConfirmView as DjangoPasswordResetConfirmView
from django.contrib.auth.views import PasswordResetDoneView as DjangoPasswordResetDoneView
from django.contrib.auth.views import PasswordResetView as DjangoPasswordResetView
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils.translation import gettext as _

from apps.accounts.forms import (
    EmailAuthenticationForm,
    StyledPasswordResetForm,
    StyledSetPasswordForm,
)
from apps.accounts.services import verify_email_token


class LoginView(DjangoLoginView):
    template_name = "accounts/login.html"
    authentication_form = EmailAuthenticationForm
    redirect_authenticated_user = True


class LogoutView(DjangoLogoutView):
    pass


def verify_email(request: HttpRequest, token: str) -> HttpResponse:
    """Consume an email-verification token sent via `services.send_verification_email`."""
    user = verify_email_token(token)
    if user is not None:
        messages.success(request, _("Email verified"))
        return redirect("accounts:login")
    return render(request, "accounts/verify_failed.html", status=400)


class PasswordResetView(DjangoPasswordResetView):
    template_name = "accounts/password_reset_form.html"
    email_template_name = "emails/password_reset_email.txt"
    form_class = StyledPasswordResetForm
    success_url = reverse_lazy("accounts:password-reset-done")


class PasswordResetDoneView(DjangoPasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"


class PasswordResetConfirmView(DjangoPasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    form_class = StyledSetPasswordForm
    success_url = reverse_lazy("accounts:password-reset-complete")


class PasswordResetCompleteView(DjangoPasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"

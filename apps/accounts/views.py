"""HTTP views for the accounts app: login, logout and self-service password
change (TZ FR-AUTH-001, 003).

Email verification (FR-AUTH-002) and the mail-based password reset are gone —
see `docs/tz-chetlashish.md`. An administrator resets a forgotten password from
the management panel instead.
"""

from django.contrib.auth.views import LoginView as DjangoLoginView
from django.contrib.auth.views import LogoutView as DjangoLogoutView
from django.contrib.auth.views import PasswordChangeDoneView as DjangoPasswordChangeDoneView
from django.contrib.auth.views import PasswordChangeView as DjangoPasswordChangeView
from django.urls import reverse_lazy

from apps.accounts.forms import PhoneAuthenticationForm, StyledPasswordChangeForm


class LoginView(DjangoLoginView):
    template_name = "accounts/login.html"
    authentication_form = PhoneAuthenticationForm
    redirect_authenticated_user = True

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


class LogoutView(DjangoLogoutView):
    pass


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


class PasswordChangeDoneView(DjangoPasswordChangeDoneView):
    template_name = "accounts/password_change_done.html"

"""HTTP views for the accounts app: login, logout and self-service password
change (TZ FR-AUTH-001, 003).

Email verification (FR-AUTH-002) and the mail-based password reset are gone —
see `docs/tz-chetlashish.md`. An administrator resets a forgotten password from
the management panel instead.
"""

from django.contrib import messages
from django.contrib.auth.views import LoginView as DjangoLoginView
from django.contrib.auth.views import LogoutView as DjangoLogoutView
from django.contrib.auth.views import PasswordChangeDoneView as DjangoPasswordChangeDoneView
from django.contrib.auth.views import PasswordChangeView as DjangoPasswordChangeView
from django.urls import reverse_lazy
from django.utils.translation import gettext as _

from apps.accounts.forms import EmailAuthenticationForm, StyledPasswordChangeForm


class LoginView(DjangoLoginView):
    template_name = "accounts/login.html"
    authentication_form = EmailAuthenticationForm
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

    def form_valid(self, form):
        """Kirish sessiya holatini o'zgartiradi — tasdiqni xabar bilan aytamiz.

        Django'ning o'z `auth/views.py` fayli `messages` ni umuman ishlatmaydi,
        shuning uchun bu takroriy xabar emas.

        Xato yo'lida ATAYLAB xabar qo'shilmaydi: sabab forma non-field xatosi
        sifatida sahifada ko'rsatiladi va u "telefon yoki parol noto'g'ri" deb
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

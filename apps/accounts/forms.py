"""Forms for the accounts app (login, password change — TZ FR-AUTH-001, 003).

The login identifier is an email address. Email verification (FR-AUTH-002) and
the self-service password reset (FR-AUTH-003) live alongside the
administrator-driven reset in `apps/accounts/management_views.py`, which stays
as the only recovery path when the mailbox itself is unreachable.
"""

from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.forms import CharField, PasswordInput
from django.utils.translation import gettext_lazy as _

from apps.common.email import EMAIL_MAX_LENGTH
from apps.common.form_fields import NormalizedEmailField, NormalizedEmailInput
from apps.common.form_styles import INPUT_CLASSES


class EmailAuthenticationForm(AuthenticationForm):
    """Login form for the custom `User` model, whose `USERNAME_FIELD` is `email`.

    The field is deliberately still called `username`: both
    `AuthenticationForm.clean()` and django-axes' `AXES_USERNAME_FORM_FIELD`
    default rely on that name. Normalization happens inside
    `NormalizedEmailField`, because the database stores `alice@example.com`
    while a person may well type `Alice@Example.COM`. django-axes counts
    lockouts through `apps.accounts.auth_hooks.axes_username`, which normalizes
    the raw POST value independently — the two are not the same path and both
    are needed.
    """

    error_messages = {
        **AuthenticationForm.error_messages,
        # Django's own text ends "…both fields may be case-sensitive", which is
        # now untrue: the address is not. It also names WHICH field is wrong;
        # we generalise on purpose so a wrong password and an unknown account
        # are indistinguishable (account enumeration).
        "invalid_login": _("Email address or password is incorrect."),
        "inactive": _("This account has been blocked. Contact the Organizing Committee."),
    }

    username = NormalizedEmailField(
        label=_("Email address"),
        # `AuthenticationForm.__init__` overwrites this from the model field
        # anyway; stating it keeps the field correct on its own.
        max_length=EMAIL_MAX_LENGTH,
        widget=NormalizedEmailInput(attrs={"autofocus": True}),
    )
    password = CharField(
        label=_("Password"),
        strip=False,
        widget=PasswordInput(attrs={"autocomplete": "current-password", "class": INPUT_CLASSES}),
    )


class StyledPasswordChangeForm(PasswordChangeForm):
    """`PasswordChangeForm` with the project's input styling (FR-AUTH-003)."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({"class": INPUT_CLASSES})

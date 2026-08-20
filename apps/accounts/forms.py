"""Forms for the accounts app (login, password change — TZ FR-AUTH-001, 003).

FR-AUTH-002 (email verification) and the self-service email password reset are
gone: the login identifier is a phone number and there is no mail channel at
all. A user who forgets the password asks an administrator to reset it
(`apps/accounts/management_views.py`); a user who knows it changes it here.
"""

from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.forms import CharField, PasswordInput
from django.utils.translation import gettext_lazy as _

from apps.common.form_fields import UzPhoneField, UzPhoneInput
from apps.common.form_styles import INPUT_CLASSES
from apps.common.phone import PHONE_MAX_LENGTH


class PhoneAuthenticationForm(AuthenticationForm):
    """Login form for the custom `User` model, whose `USERNAME_FIELD` is `phone`.

    The field is deliberately still called `username`: both
    `AuthenticationForm.clean()` and django-axes' `AXES_USERNAME_FORM_FIELD`
    default rely on that name. Normalization happens inside `UzPhoneField`,
    because the database stores `+998901234567` while a person may well type
    `90 123 45 67`. django-axes counts lockouts through
    `apps.accounts.auth_hooks.axes_username`, which normalizes the raw POST
    value independently — the two are not the same path and both are needed.
    """

    username = UzPhoneField(
        label=_("Phone number"),
        # `AuthenticationForm.__init__` overwrites this from the model field
        # (32) anyway; stating it keeps the field correct on its own.
        max_length=PHONE_MAX_LENGTH,
        widget=UzPhoneInput(attrs={"autofocus": True}),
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

"""Forms for the accounts app (login, password change — TZ FR-AUTH-001, 003).

FR-AUTH-002 (email verification) and the self-service email password reset are
gone: the login identifier is a phone number and there is no mail channel at
all. A user who forgets the password asks an administrator to reset it
(`apps/accounts/management_views.py`); a user who knows it changes it here.
"""

from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.core.exceptions import ValidationError
from django.forms import CharField, PasswordInput, TextInput
from django.utils.translation import gettext_lazy as _

from apps.common.form_styles import INPUT_CLASSES
from apps.common.phone import INVALID_PHONE_MESSAGE, PHONE_MAX_LENGTH, normalize_uz_phone


class PhoneAuthenticationForm(AuthenticationForm):
    """Login form for the custom `User` model, whose `USERNAME_FIELD` is `phone`.

    The field is deliberately still called `username`: both
    `AuthenticationForm.clean()` and django-axes' `AXES_USERNAME_FORM_FIELD`
    default rely on that name. Normalization happens in `clean_username`,
    because the database stores `+998901234567` while a person may well type
    `90 123 45 67`.
    """

    username = CharField(
        label=_("Phone number"),
        max_length=PHONE_MAX_LENGTH,
        widget=TextInput(
            attrs={
                "autofocus": True,
                "autocomplete": "tel",
                "inputmode": "tel",
                "placeholder": "+998 90 123 45 67",
                "class": INPUT_CLASSES,
            }
        ),
    )
    password = CharField(
        label=_("Password"),
        strip=False,
        widget=PasswordInput(attrs={"autocomplete": "current-password", "class": INPUT_CLASSES}),
    )

    def clean_username(self) -> str:
        try:
            return normalize_uz_phone(self.cleaned_data.get("username", ""))
        except ValidationError:
            raise ValidationError(INVALID_PHONE_MESSAGE, code="invalid_phone") from None


class StyledPasswordChangeForm(PasswordChangeForm):
    """`PasswordChangeForm` with the project's input styling (FR-AUTH-003)."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({"class": INPUT_CLASSES})

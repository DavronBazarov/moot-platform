"""Forms for the accounts app (login, password reset — TZ FR-AUTH-001..003)."""

from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm, SetPasswordForm
from django.forms import CharField, EmailField, EmailInput, PasswordInput
from django.utils.translation import gettext_lazy as _

INPUT_CLASSES = (
    "w-full rounded-md border border-slate-300 px-3 py-2 text-sm "
    "focus:border-slate-500 focus:outline-none"
)


class EmailAuthenticationForm(AuthenticationForm):
    """Login form for the custom `User` model, whose `USERNAME_FIELD` is `email`."""

    username = EmailField(
        label=_("Email"),
        widget=EmailInput(
            attrs={"autofocus": True, "autocomplete": "email", "class": INPUT_CLASSES}
        ),
    )
    password = CharField(
        label=_("Password"),
        strip=False,
        widget=PasswordInput(attrs={"autocomplete": "current-password", "class": INPUT_CLASSES}),
    )


class StyledPasswordResetForm(PasswordResetForm):
    """`PasswordResetForm` with Tailwind classes applied to its widget (FR-AUTH-003)."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["email"].widget.attrs.update({"class": INPUT_CLASSES, "autocomplete": "email"})


class StyledSetPasswordForm(SetPasswordForm):
    """`SetPasswordForm` with Tailwind classes applied to its widgets (FR-AUTH-003)."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({"class": INPUT_CLASSES})

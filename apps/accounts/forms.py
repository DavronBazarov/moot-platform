"""Forms for the accounts app (TZ FR-AUTH-001, 002, 003).

The login identifier is an email address. Email verification (FR-AUTH-002) and
the self-service password reset (FR-AUTH-003) live here; they run alongside the
administrator-driven reset in `apps/accounts/management_views.py`, which stays
as the only recovery path when the mailbox itself is unreachable.
"""

from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    PasswordResetForm,
    SetPasswordForm,
)
from django.core.exceptions import ValidationError
from django.forms import CharField, Form, PasswordInput
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import User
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


class StyledSetPasswordForm(SetPasswordForm):
    """The "choose a new password" half of the reset flow (FR-AUTH-003).

    No current password is asked for — the person reaching this form proved
    control of the mailbox instead, which is the whole point of a reset.
    """

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({"class": INPUT_CLASSES})


class EmailPasswordResetForm(PasswordResetForm):
    """Recovery request: asks for the address and queues the link.

    Two deliberate properties.

    **The response never reveals whether the address is registered.** Django's
    own view redirects to the same "check your mail" page either way, and
    `get_users()` silently yields nothing for an unknown address, a blocked
    account (`is_active=False`) or one with an unusable password. That is not
    an oversight to be "improved": an endpoint that answers differently for a
    known address is an account-enumeration oracle, and this one is anonymous
    and public.

    **Nothing is delivered inside the request.** Django's base class talks to
    the SMTP relay while the browser waits; here the mail is handed to
    `queue_email`, which writes an `EmailLog` row and defers the Celery task
    until the transaction commits. A relay that is slow or down therefore
    costs the person nothing — the page still renders, and
    `requeue_stale_emails` picks the row up later.

    The override sits on `save()` rather than on the base class's per-message
    delivery hook, because none of that hook's arguments (subject template,
    body template, `from_email`, `html_email_template_name`) mean anything on
    the queued path: the body is rendered by the worker, from a template pair
    named by `EmailLog.template`, in the RECIPIENT's language rather than in
    the language of the browser that happened to ask.
    """

    email = NormalizedEmailField(
        label=_("Email address"),
        max_length=EMAIL_MAX_LENGTH,
        widget=NormalizedEmailInput(attrs={"autofocus": True}),
    )

    def save(self, *args, **kwargs) -> None:
        """Queue one recovery mail per matching account. Signature: see above.

        `*args, **kwargs` swallow everything `PasswordResetView` passes down
        (`use_https`, `token_generator`, `request`, the template names …) so
        the view needs no special-casing.
        """
        from apps.accounts.emails import PASSWORD_RESET_SUBJECT, PASSWORD_RESET_TEMPLATE
        from apps.notifications.email import queue_email

        for user in self.get_users(self.cleaned_data["email"]):
            # The context stays EMPTY — the link is minted at delivery time by
            # the registered context builder, so no token is ever stored.
            queue_email(user, PASSWORD_RESET_SUBJECT, template=PASSWORD_RESET_TEMPLATE)


class EmailChangeForm(Form):
    """Move the account to another address (FR-AUTH-002).

    The current password is mandatory. Without it, a session someone else got
    hold of — a shared laptop, a stolen cookie — turns into permanent account
    theft: move the address, ask for a reset link, and the real owner is
    locked out of their own account with no way back.
    """

    email = NormalizedEmailField(
        label=_("New email address"),
        max_length=EMAIL_MAX_LENGTH,
    )
    current_password = CharField(
        label=_("Current password"),
        strip=False,
        widget=PasswordInput(attrs={"autocomplete": "current-password", "class": INPUT_CLASSES}),
        help_text=_("Confirm it is really you before the recovery address moves."),
    )

    def __init__(self, user: User, *args, **kwargs) -> None:
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_email(self) -> str:
        # `NormalizedEmailField` has already lower-cased it, so a plain `=` IS
        # the case-insensitive comparison (`apps/common/email.py`).
        email = self.cleaned_data["email"]
        if email == self.user.email:
            raise ValidationError(_("This is already your email address."))
        if User.objects.filter(email=email).exclude(pk=self.user.pk).exists():
            raise ValidationError(_("An account with this email address already exists."))
        return email

    def clean_current_password(self) -> str:
        password = self.cleaned_data["current_password"]
        if not self.user.check_password(password):
            raise ValidationError(_("Your current password was entered incorrectly."))
        return password

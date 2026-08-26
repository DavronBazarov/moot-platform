"""Reusable form fields shared by every app.

`NormalizedEmailField` is the single definition of "a person enters an email
address" for the whole project: the field funnels whatever comes back through
`normalize_email()`, so the database only ever sees one spelling. A form names
the class once (`Meta.field_classes`) and never restates the widget, its
attributes, or the cleaning.

Nothing here depends on JavaScript. `<input type="email">` gives the browser's
own validation and the right on-screen keyboard for free, and the server stays
the single arbiter of what is acceptable.

Class names come from `apps/common/form_styles.py`, their looks from
`static/src/input.css`. No Tailwind utility is hard-coded here.
"""

from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError
from django.forms import DateTimeField, DateTimeInput, EmailField, EmailInput

from apps.common.email import EMAIL_MAX_LENGTH, INVALID_EMAIL_MESSAGE, normalize_email
from apps.common.form_styles import INPUT_CLASSES

# ── Email ────────────────────────────────────────────────────────────────────

# ATAYLAB tarjima qilinmaydi: bu manzil namunasi, matn emas — uch tilda ham
# bir xil o'qiladi va tarjimon uni tasodifan buzib qo'ymaydi.
EMAIL_PLACEHOLDER = "name@example.com"


class NormalizedEmailInput(EmailInput):
    """Email box wired for the browsers and password managers people use.

    Every attribute here exists because its absence produced a real failure
    somewhere: iOS Safari capitalises the first letter of a text field, and a
    person who cannot see that their address starts with `A` gets an
    "incorrect email or password" they cannot explain.
    """

    def __init__(self, attrs: dict[str, Any] | None = None) -> None:
        defaults: dict[str, Any] = {
            "class": INPUT_CLASSES,
            # `username`, NOT `email`: password managers pair the identifier
            # with `current-password` through this exact token. `email` makes
            # them offer a contact address instead of the saved login.
            "autocomplete": "username",
            "autocapitalize": "none",
            "autocorrect": "off",
            "spellcheck": "false",
            "inputmode": "email",
            "placeholder": EMAIL_PLACEHOLDER,
        }
        defaults.update(attrs or {})
        super().__init__(defaults)


class NormalizedEmailField(EmailField):
    """`EmailField` that always yields a lower-cased address — or a clear error.

    Normalization lives in `to_python()` rather than a per-form `clean_email()`,
    so a form that forgets to write one still cannot store `Foo@X.COM`.
    Uniqueness checks stay in the forms that need them, and they may compare
    with a plain `=` because what reaches them is already normalized — writing
    `__iexact` there would quietly paper over a value that skipped this field.
    """

    widget = NormalizedEmailInput

    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("max_length", EMAIL_MAX_LENGTH)
        super().__init__(**kwargs)

    def to_python(self, value: Any) -> Any:
        value = super().to_python(value)
        if value in self.empty_values:
            return value
        try:
            return normalize_email(value)
        except ValidationError:
            raise ValidationError(INVALID_EMAIL_MESSAGE, code="invalid_email") from None


# ── datetime-local ───────────────────────────────────────────────────────────
# A browser's `datetime-local` input accepts exactly one syntax and silently
# renders EMPTY for anything else. Django's default output is localised
# ("15.01.2030 09:00:00" under `uz`), so an edit form shows a blank box where
# a date should be — and saving it writes the blank back, quietly erasing the
# value. Both halves have to be stated: `format` for rendering, `input_formats`
# for parsing what comes back.
# Tanlov O'zbekistonda o'tkaziladi va yozilayotgan deyarli har bir qatorda shu
# mamlakat turadi, shuning uchun maydon to'ldirilgan holda ochiladi — chet ellik
# ishtirokchi uni ustidan yozadi.
#
# ATAYLAB tarjima qilinmaydi: `country` — erkin matn va administrator uni
# qidiruv/filtrda ishlatadi (`Institution` admin: `list_filter = ["country"]`).
# Tarjima qilinsa bitta mamlakat bazada uch xil satr bo'lib yotardi.
DEFAULT_COUNTRY = "Uzbekistan"

DATETIME_LOCAL_FORMAT = "%Y-%m-%dT%H:%M"
DATETIME_LOCAL_INPUT_FORMATS = ["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"]


class DateTimeLocalInput(DateTimeInput):
    """`<input type="datetime-local">` that can actually show its own value."""

    input_type = "datetime-local"

    def __init__(self, attrs=None, format=None) -> None:  # noqa: A002 — Django's name
        super().__init__(attrs=attrs, format=format or DATETIME_LOCAL_FORMAT)


class DateTimeLocalField(DateTimeField):
    """Use this instead of writing the widget and the formats out by hand.

    Every form in the project that took a date got this wrong the same way,
    because getting it right means remembering two separate settings that
    live on two different objects. Here they cannot come apart.
    """

    widget = DateTimeLocalInput

    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("input_formats", DATETIME_LOCAL_INPUT_FORMATS)
        super().__init__(**kwargs)

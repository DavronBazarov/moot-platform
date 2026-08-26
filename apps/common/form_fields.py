"""Reusable form fields shared by every app.

`UzPhoneField` is the single definition of "a person enters a phone number"
for the whole project. The widget paints an unmodifiable `+998` beside the
box; the field funnels whatever comes back through `normalize_uz_phone()`.
A form names the class once (`Meta.field_classes`) and never restates the
widget, its attributes, or the cleaning.

Everything degrades. With JavaScript off the field is a plain text input,
the painted `+998` is still there (it is HTML, not script), and the server
still accepts `901234567`, `+998901234567` and every other spelling.
`static/js/uz-phone.js` only adds the live grouping.

Class names come from `apps/common/form_styles.py`, their looks from
`static/src/input.css`. No Tailwind utility is hard-coded here.
"""

from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError
from django.forms import CharField, DateTimeField, DateTimeInput, EmailField, EmailInput, TextInput
from django.template.loader import render_to_string

from apps.common.email import EMAIL_MAX_LENGTH, INVALID_EMAIL_MESSAGE, normalize_email
from apps.common.form_styles import INPUT_CLASSES
from apps.common.phone import (
    COUNTRY_CODE,
    INVALID_PHONE_MESSAGE,
    NATIONAL_LENGTH,
    group_uz_national,
    normalize_uz_phone,
    uz_national_digits,
)

# `.input` carries the shared look, `.input-phone` reserves the room the
# painted country code sits in.
PHONE_INPUT_CLASSES = f"{INPUT_CLASSES} input-phone"
# The national part only — the country code is drawn, not typed.
PHONE_PLACEHOLDER = "90 123 45 67"
PHONE_WRAPPER_TEMPLATE = "common/widgets/uz_phone.html"

# ATAYLAB tarjima qilinmaydi: bu manzil namunasi, matn emas — uch tilda ham
# bir xil o'qiladi va tarjimon uni tasodifan buzib qo'ymaydi.
EMAIL_PLACEHOLDER = "name@example.com"


class UzPhoneInput(TextInput):
    """Phone box with an immutable `+998` painted beside it.

    The country code is not part of the input's value, so there is nothing
    for anyone to delete: it is a `pointer-events-none` label drawn over the
    field — the same pattern the search boxes use for their icon
    (`templates/management/includes/list_toolbar.html`). The person types the
    nine national digits; a full international number pasted in still works,
    because the server normalizes either spelling.

    The wrapper markup is a normal project template rendered through the
    project's engine, while Django still renders the `<input>` itself. A
    `template_name` would instead be resolved by the separate form renderer,
    which only sees `django/forms/templates` and app `templates/`
    directories: a lookup nothing in the code base points at, no linter can
    follow, and — since this project has no app template directory yet —
    one that needs a process restart before it resolves at all.
    """

    input_type = "tel"

    def __init__(self, attrs: dict[str, Any] | None = None) -> None:
        defaults: dict[str, Any] = {
            "class": PHONE_INPUT_CLASSES,
            # The country code is rendered outside the control, so the
            # autofill token is the national one, not "tel".
            "autocomplete": "tel-national",
            # `type=tel` asks for the phone keypad; `inputmode=numeric` drops
            # its `+ * #` keys, which could only produce input the mask has
            # to throw away again.
            "inputmode": "numeric",
            "placeholder": PHONE_PLACEHOLDER,
            # Hook for `static/js/uz-phone.js`. The script delegates from
            # `document`, so fields swapped in by HTMX later need no init.
            "data-uz-phone": True,
            # Translated text for `setCustomValidity()`. A lazy string is
            # resolved by `attrs.html` in the active language.
            "data-uz-phone-message": INVALID_PHONE_MESSAGE,
            # No `pattern` on purpose: without JavaScript a person may quite
            # legitimately type `+998901234567`, and a digits-only pattern
            # would paint that red. Live feedback comes from
            # `setCustomValidity()` instead, so the server's rules are never
            # written down a second time to drift out of sync.
        }
        defaults.update(attrs or {})
        super().__init__(defaults)

    def format_value(self, value: Any) -> str | None:
        """Show the national part only — the country code is painted.

        A value the server could not read is redisplayed EXACTLY as it was
        submitted. Reshaping it would hide the mistake the person has to fix,
        and `+998` showing twice for a moment is the smaller evil. The mask
        follows the same rule, so the screen looks the same with or without
        JavaScript.
        """
        if value is None:
            return None
        text = str(value).strip()
        if not text:
            return ""
        digits = uz_national_digits(text)
        if len(digits) == NATIONAL_LENGTH:
            return group_uz_national(digits)
        return text

    def get_context(self, name: str, value: Any, attrs: dict[str, Any] | None) -> dict[str, Any]:
        context = super().get_context(name, value, attrs)
        widget = context["widget"]
        widget_attrs = widget["attrs"]
        widget_id = widget_attrs.get("id") or f"id_{name}"
        hint_id = f"{widget_id}_country"
        # `BoundField.build_widget_attrs()` fills `aria-describedby` with the
        # help-text id — but only when the widget has not set one itself. So
        # the extra ids are appended HERE, after that has run, and whatever
        # Django put stays in front. `{id}_error` is added unconditionally:
        # an `aria-describedby` pointing at a missing element is ignored by
        # assistive tech, so this works out on every Django version instead
        # of depending on one version's behaviour.
        described = str(widget_attrs.get("aria-describedby", "")).split()
        for extra in (f"{widget_id}_error", hint_id):
            if extra not in described:
                described.append(extra)
        widget_attrs["aria-describedby"] = " ".join(described)
        widget["country_code"] = COUNTRY_CODE
        widget["hint_id"] = hint_id
        return context

    def render(self, name, value, attrs=None, renderer=None):
        # `super().render()` builds the context again; `get_context()` never
        # mutates `self.attrs` (`build_attrs` returns a fresh dict), so the
        # second pass is identical to the first and the extra ids are not
        # appended twice.
        context = self.get_context(name, value, attrs)
        context["input_html"] = super().render(name, value, attrs, renderer)
        return render_to_string(PHONE_WRAPPER_TEMPLATE, context)


class UzPhoneField(CharField):
    """`CharField` that always yields `+998XXXXXXXXX` — or a clear error.

    Normalization lives in `to_python()` rather than a per-form
    `clean_phone()`, so a form that forgets to write one still cannot store
    a raw `90 123 45 67`. Uniqueness checks stay in the forms that need
    them, and they may compare stored values directly because what reaches
    them is already normalized.

    `max_length` is deliberately NOT narrowed: `AuthenticationForm.__init__`
    forces the model's 32 onto the widget anyway, and a `maxlength` of 12
    would make the browser silently truncate a pasted `+998 90 123 45 67`.
    """

    widget = UzPhoneInput

    def to_python(self, value: Any) -> Any:
        value = super().to_python(value)
        if value in self.empty_values:
            return value
        try:
            return normalize_uz_phone(value)
        except ValidationError:
            raise ValidationError(INVALID_PHONE_MESSAGE, code="invalid_phone") from None


# ── Email ────────────────────────────────────────────────────────────────────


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

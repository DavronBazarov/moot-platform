"""`apps.common.form_fields.NormalizedEmailField` va uning vidjeti.

Maydon `to_python()` da normallashtiradi, `clean_email()` da emas: forma
uni yozishni unutsa ham bazaga `Foo@X.COM` tushmasligi kerak.

Vidjet atributlari ham shu yerda qulflanadi — ularning har biri haqiqiy
nosozlikdan kelib chiqqan (iOS Safari birinchi harfni kattalashtiradi, parol
menejerlari `username` tokenini qidiradi).
"""

import pytest
from django.forms import Form
from django.utils import translation

from apps.common.email import EMAIL_MAX_LENGTH, INVALID_EMAIL_MESSAGE
from apps.common.form_fields import (
    EMAIL_PLACEHOLDER,
    NormalizedEmailField,
    NormalizedEmailInput,
)
from apps.common.tests.test_email import ACCEPTED_SPELLINGS, NORMALIZED


class EmailForm(Form):
    email = NormalizedEmailField()


class OptionalEmailForm(Form):
    email = NormalizedEmailField(required=False)


@pytest.mark.parametrize("raw", ACCEPTED_SPELLINGS)
def test_field_normalizes_every_accepted_spelling(raw):
    form = EmailForm(data={"email": raw})
    assert form.is_valid(), form.errors
    assert form.cleaned_data["email"] == NORMALIZED


@pytest.mark.parametrize("raw", ["alice", "alice@", "a@b@c.com", "alice example.com"])
def test_field_rejects_unreadable_addresses(raw):
    form = EmailForm(data={"email": raw})
    assert not form.is_valid()
    assert form.errors["email"] == [str(INVALID_EMAIL_MESSAGE)]


def test_field_rejects_a_value_longer_than_the_column():
    local = "a" * (EMAIL_MAX_LENGTH - len("@example.com") + 1)
    form = EmailForm(data={"email": f"{local}@example.com"})
    assert not form.is_valid()


def test_optional_field_accepts_empty():
    form = OptionalEmailForm(data={"email": ""})
    assert form.is_valid(), form.errors
    assert form.cleaned_data["email"] == ""


def test_error_message_is_translated():
    """Xato matni bitta lazy satrdan keladi, ya'ni uch tilda ham to'g'ri chiqadi."""
    with translation.override("uz"):
        form = EmailForm(data={"email": "not-an-email"})
        assert not form.is_valid()
        assert form.errors["email"] == [str(INVALID_EMAIL_MESSAGE)]


def test_widget_pairs_username_with_current_password():
    """`autocomplete="email"` bo'lsa parol menejeri saqlangan login o'rniga
    aloqa manzilini taklif qiladi."""
    attrs = NormalizedEmailInput().attrs
    assert attrs["autocomplete"] == "username"


def test_widget_does_not_autocapitalize():
    """iOS Safari birinchi harfni kattalashtiradi; odam buni ko'rmaydi va
    "manzil yoki parol noto'g'ri" xabarini tushuntira olmaydi."""
    attrs = NormalizedEmailInput().attrs
    assert attrs["autocapitalize"] == "none"
    assert attrs["autocorrect"] == "off"
    assert attrs["spellcheck"] == "false"


def test_widget_renders_a_type_email_input():
    html = NormalizedEmailInput().render("email", "")
    assert 'type="email"' in html
    assert EMAIL_PLACEHOLDER in html


def test_extra_widget_attrs_do_not_lose_the_defaults():
    attrs = NormalizedEmailInput(attrs={"autofocus": True}).attrs
    assert attrs["autofocus"] is True
    assert attrs["autocomplete"] == "username"


def test_field_max_length_matches_the_column():
    assert NormalizedEmailField().max_length == EMAIL_MAX_LENGTH


def test_a_form_may_swap_it_in_through_field_classes():
    """`Meta.field_classes = {"email": NormalizedEmailField}` ishlashi uchun
    u `EmailField` vorisi bo'lishi shart."""
    from django.forms import EmailField as DjangoEmailField

    assert issubclass(NormalizedEmailField, DjangoEmailField)


def test_normalization_survives_a_form_that_forgets_clean_email():
    """Aynan shuning uchun normalizatsiya `to_python()` da turadi."""

    class Sloppy(Form):
        email = NormalizedEmailField()

    form = Sloppy(data={"email": "ALICE@EXAMPLE.COM"})
    assert form.is_valid()
    assert form.cleaned_data["email"] == NORMALIZED

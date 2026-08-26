"""Tests for the accounts auth slice: email login and self-service password
change (TZ FR-AUTH-001, 003).

The identifier is an email address, stored lower-cased and matched exactly, so
this module also guards what a person is allowed to type: mixed case and stray
whitespace must reach the same account.

Email verification (FR-AUTH-002) and the mail-based password reset are not
wired up yet — the routes still do not exist (see the last test). Until they
do, an administrator resets a forgotten password from the management panel
(`test_management_accounts.py`).
"""

import pytest
from django.urls import NoReverseMatch, reverse

from apps.accounts.models import Roles, User
from apps.common.tests.helpers import TEST_PASSWORD, email, email_for_role

pytestmark = pytest.mark.django_db

PASSWORD = TEST_PASSWORD
# Indeks `AUTO_INDEX_BASE` (5 000 000) dan kichik — avtomatik hisoblagichdan
# kelgan manzil bilan hech qachon to'qnashmaydi.
EMAIL = email(1)
# Ismga o'xshash manzil: parol o'xshashligi validatori aynan shunday manzilda
# ma'noli ishlaydi (`aziza`, `karimova` — alohida bo'laklar).
NAMED_EMAIL = "aziza.karimova@example.test"


@pytest.fixture
def user() -> User:
    return User.objects.create_user(email=EMAIL, password=PASSWORD, role=Roles.TEAM)


# -- Login -------------------------------------------------------------------


def test_login_page_renders(client):
    response = client.get(reverse("accounts:login"))
    assert response.status_code == 200
    assert "form" in response.context


def test_login_field_is_labelled_as_an_email_address(client):
    response = client.get(reverse("accounts:login"))
    field = response.context["form"].fields["username"]
    # The form field is still named `username` on purpose — `AuthenticationForm`
    # and django-axes both key off that name.
    assert str(field.label) == "Email address"


def test_successful_login_redirects(client, user):
    response = client.post(reverse("accounts:login"), {"username": EMAIL, "password": PASSWORD})
    assert response.status_code == 302
    assert client.session.get("_auth_user_id") == str(user.pk)


# -- Where signing in leads --------------------------------------------------
#
# `LOGIN_REDIRECT_URL` is a single address, but the roles do not share a
# destination, and the front page carries no link to either cabinet. A
# representative who signed in used to land on the public site with no way to
# reach `/team/` except by typing it.


@pytest.mark.parametrize(
    ("role", "destination"),
    [
        (Roles.TEAM, "/team/"),
        (Roles.JUDGE, "/judge/"),
        (Roles.ADMIN, "/"),
        (Roles.SUPERADMIN, "/"),
    ],
)
def test_login_lands_on_the_cabinet_that_belongs_to_the_role(client, role, destination):
    address = email_for_role(role)
    User.objects.create_user(email=address, password=PASSWORD, role=role)

    response = client.post(reverse("accounts:login"), {"username": address, "password": PASSWORD})

    assert response.url == destination


def test_an_explicit_next_still_wins(client, user):
    """Someone sent to the login page from a deep link goes back to it."""
    response = client.post(
        reverse("accounts:login") + "?next=/calendar/",
        {"username": EMAIL, "password": PASSWORD},
    )

    assert response.url == "/calendar/"


def test_the_header_offers_the_cabinet_to_whoever_has_one(client, user):
    client.force_login(user)

    body = client.get("/").content.decode()

    assert body.count('href="/team/"') >= 1


def test_the_header_offers_no_cabinet_to_a_role_without_one(client):
    admin = User.objects.create_user(
        email=email_for_role(Roles.ADMIN), password=PASSWORD, role=Roles.ADMIN
    )
    client.force_login(admin)

    body = client.get("/").content.decode()

    assert 'href="/team/"' not in body
    assert 'href="/judge/"' not in body


def test_the_cabinet_is_a_signpost_not_a_gate(client):
    """Hiding the link is not the protection — the view is (TZ §18.2)."""
    stranger = User.objects.create_user(
        email=email_for_role(Roles.JUDGE), password=PASSWORD, role=Roles.JUDGE
    )
    client.force_login(stranger)

    assert client.get("/team/").status_code == 403


@pytest.mark.parametrize(
    "raw",
    [
        EMAIL,
        EMAIL.upper(),
        EMAIL.capitalize(),
        f"  {EMAIL}  ",
        f"\t{EMAIL.upper()} ",
    ],
)
def test_login_accepts_every_spelling_of_the_same_address(client, user, raw):
    """All of these are one account: the address is stored lower-cased and
    `ModelBackend` looks for an EXACT match, so the spelling has to collapse
    before the lookup — otherwise iOS Safari's auto-capitalised first letter
    alone would lock a person out of their own account."""
    response = client.post(reverse("accounts:login"), {"username": raw, "password": PASSWORD})

    assert response.status_code == 302
    assert client.session.get("_auth_user_id") == str(user.pk)


def test_login_rejects_a_value_that_is_not_an_address_without_authenticating(client, user):
    response = client.post(
        reverse("accounts:login"), {"username": "not-an-email", "password": PASSWORD}
    )
    assert response.status_code == 200
    assert response.context["form"].errors["username"]
    assert not response.wsgi_request.user.is_authenticated
    assert client.session.get("_auth_user_id") is None


def test_authenticated_user_is_redirected_away_from_login(client, user):
    client.force_login(user)
    response = client.get(reverse("accounts:login"))
    # redirect_authenticated_user=True: an authenticated user hitting login is bounced away
    assert response.status_code == 302


def test_wrong_password_rerenders_with_error(client, user):
    response = client.post(
        reverse("accounts:login"), {"username": EMAIL, "password": "wrong-password"}
    )
    assert response.status_code == 200
    assert response.context["form"].errors
    assert not response.wsgi_request.user.is_authenticated


def test_login_error_message_does_not_say_which_field_was_wrong(client, user):
    """An unknown address and a wrong password must be indistinguishable —
    otherwise the login page becomes an account-enumeration oracle."""
    unknown = client.post(reverse("accounts:login"), {"username": email(2), "password": PASSWORD})
    wrong_password = client.post(
        reverse("accounts:login"), {"username": EMAIL, "password": "wrong-password"}
    )

    message = unknown.context["form"].non_field_errors()
    assert message == wrong_password.context["form"].non_field_errors()
    assert message == ["Email address or password is incorrect."]


def test_inactive_user_cannot_log_in(client, user):
    user.is_active = False
    user.save(update_fields=["is_active"])

    response = client.post(reverse("accounts:login"), {"username": EMAIL, "password": PASSWORD})
    assert response.status_code == 200
    assert response.context["form"].errors
    assert not response.wsgi_request.user.is_authenticated


def test_login_page_offers_no_self_service_reset(client):
    """Password reset by mail is gone; the page must not link to a dead route."""
    content = client.get(reverse("accounts:login")).content.decode()
    assert "password-reset" not in content
    assert "Organizing Committee" in content


# -- The email box itself (apps/common/form_fields.py) ------------------------


def test_login_page_offers_an_email_box_wired_for_password_managers(client):
    """`autocomplete="username"` (NOT `email`) is what pairs the identifier
    with `current-password` in a password manager, and `autocapitalize="none"`
    stops iOS Safari from typing an address the database can never match."""
    content = client.get(reverse("accounts:login")).content.decode()

    assert 'autocomplete="username"' in content
    assert 'autocapitalize="none"' in content
    assert 'inputmode="email"' in content
    assert 'placeholder="name@example.com"' in content


# -- Password change (FR-AUTH-003, D7) -------------------------------------------


def test_password_change_requires_login(client):
    response = client.get(reverse("accounts:password-change"))
    assert response.status_code == 302
    assert reverse("accounts:login") in response.url


def test_password_change_updates_password(client, user):
    client.force_login(user)

    response = client.post(
        reverse("accounts:password-change"),
        {
            "old_password": PASSWORD,
            "new_password1": "another-strong-passw0rd",
            "new_password2": "another-strong-passw0rd",
        },
    )

    assert response.status_code == 302
    assert response.url == reverse("accounts:password-change-done")
    user.refresh_from_db()
    assert user.check_password("another-strong-passw0rd")
    # `PasswordChangeView` refreshes the session auth hash — the caller stays in.
    assert client.session.get("_auth_user_id") == str(user.pk)


def test_password_change_rejects_wrong_current_password(client, user):
    client.force_login(user)

    response = client.post(
        reverse("accounts:password-change"),
        {
            "old_password": "not-my-password",
            "new_password1": "another-strong-passw0rd",
            "new_password2": "another-strong-passw0rd",
        },
    )

    assert response.status_code == 200
    assert response.context["form"].errors["old_password"]
    user.refresh_from_db()
    assert user.check_password(PASSWORD)


def test_password_change_rejects_password_equal_to_own_email(client, user):
    """`AUTH_PASSWORD_VALIDATORS[0]["OPTIONS"]["user_attributes"]` names
    `email` — the default list names `username`, a field this model does not
    have, and `getattr` would skip it in silence, leaving the check dead."""
    client.force_login(user)

    response = client.post(
        reverse("accounts:password-change"),
        {
            "old_password": PASSWORD,
            "new_password1": EMAIL,
            "new_password2": EMAIL,
        },
    )

    assert response.status_code == 200
    assert response.context["form"].errors
    user.refresh_from_db()
    assert user.check_password(PASSWORD)


def test_password_cannot_be_similar_to_the_email(client):
    """The validator splits the address on `\\W+`, so `aziza.karimova@…` also
    blocks a password built out of `aziza` or `karimova` — not just the whole
    address typed back verbatim."""
    person = User.objects.create_user(email=NAMED_EMAIL, password=PASSWORD, role=Roles.TEAM)
    client.force_login(person)

    response = client.post(
        reverse("accounts:password-change"),
        {
            "old_password": PASSWORD,
            "new_password1": "aziza.karimova",
            "new_password2": "aziza.karimova",
        },
    )

    assert response.status_code == 200
    assert response.context["form"].errors["new_password2"]
    person.refresh_from_db()
    assert person.check_password(PASSWORD)


def test_password_change_done_page_renders(client, user):
    client.force_login(user)
    response = client.get(reverse("accounts:password-change-done"))
    assert response.status_code == 200


# -- Removed routes ---------------------------------------------------------------


@pytest.mark.parametrize(
    "name",
    ["verify-email", "password-reset", "password-reset-done", "password-reset-confirm"],
)
def test_email_era_routes_are_gone(name):
    with pytest.raises(NoReverseMatch):
        reverse(f"accounts:{name}")

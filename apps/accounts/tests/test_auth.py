"""Tests for the accounts auth slice: phone login and self-service password
change (TZ FR-AUTH-001, 003).

Email verification (FR-AUTH-002) and the mail-based password reset are gone —
see `docs/tz-chetlashish.md`. What replaces them is covered elsewhere:
administrator-driven reset in `test_management_accounts.py`, sign-up without a
verification gate in the team/judge UI test modules.
"""

import pytest
from django.urls import NoReverseMatch, reverse

from apps.accounts.models import Roles, User

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"
PHONE = "+998900000001"


@pytest.fixture
def user() -> User:
    return User.objects.create_user(phone=PHONE, password=PASSWORD, role=Roles.TEAM)


# -- Login -------------------------------------------------------------------


def test_login_page_renders(client):
    response = client.get(reverse("accounts:login"))
    assert response.status_code == 200
    assert "form" in response.context


def test_login_field_is_labelled_as_a_phone_number(client):
    response = client.get(reverse("accounts:login"))
    field = response.context["form"].fields["username"]
    # The form field is still named `username` on purpose — `AuthenticationForm`
    # and django-axes both key off that name.
    assert str(field.label) == "Phone number"


def test_successful_login_redirects(client, user):
    response = client.post(reverse("accounts:login"), {"username": PHONE, "password": PASSWORD})
    assert response.status_code == 302
    assert response.url == "/"  # settings.LOGIN_REDIRECT_URL
    assert client.session.get("_auth_user_id") == str(user.pk)


def test_login_accepts_unnormalized_phone(client, user):
    """A person types the number the way they say it; the database holds one form."""
    response = client.post(
        reverse("accounts:login"), {"username": "90 000 00 01", "password": PASSWORD}
    )
    assert response.status_code == 302
    assert client.session.get("_auth_user_id") == str(user.pk)


@pytest.mark.parametrize(
    "raw",
    [
        "900000001",
        "90-000-00-01",
        "998 90 000 00 01",
        "+998900000001",
        "8 90 000 00 01",
        "  +998 90 000 00 01  ",
    ],
)
def test_login_accepts_every_spelling_of_the_same_number(client, user, raw):
    """All of these are the same number (`+998900000001`) written differently."""
    response = client.post(reverse("accounts:login"), {"username": raw, "password": PASSWORD})

    assert response.status_code == 302
    assert client.session.get("_auth_user_id") == str(user.pk)


def test_login_rejects_garbage_phone_without_authenticating(client, user):
    response = client.post(
        reverse("accounts:login"), {"username": "not-a-phone", "password": PASSWORD}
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
        reverse("accounts:login"), {"username": PHONE, "password": "wrong-password"}
    )
    assert response.status_code == 200
    assert response.context["form"].errors
    assert not response.wsgi_request.user.is_authenticated


def test_inactive_user_cannot_log_in(client, user):
    user.is_active = False
    user.save(update_fields=["is_active"])

    response = client.post(reverse("accounts:login"), {"username": PHONE, "password": PASSWORD})
    assert response.status_code == 200
    assert response.context["form"].errors
    assert not response.wsgi_request.user.is_authenticated


def test_login_page_offers_no_self_service_reset(client):
    """Password reset by mail is gone; the page must not link to a dead route."""
    content = client.get(reverse("accounts:login")).content.decode()
    assert "password-reset" not in content
    assert "Organizing Committee" in content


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


def test_password_change_rejects_password_equal_to_own_phone(client, user):
    """`UserAttributeSimilarityValidator` must look at `phone` now that `email`
    is gone — otherwise a user could set their own number as their password."""
    client.force_login(user)

    response = client.post(
        reverse("accounts:password-change"),
        {
            "old_password": PASSWORD,
            "new_password1": PHONE,
            "new_password2": PHONE,
        },
    )

    assert response.status_code == 200
    assert response.context["form"].errors
    user.refresh_from_db()
    assert user.check_password(PASSWORD)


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

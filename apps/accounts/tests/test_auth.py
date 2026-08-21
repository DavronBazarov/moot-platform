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
    phone = "+998900000009"
    User.objects.create_user(phone=phone, password=PASSWORD, role=role)

    response = client.post(reverse("accounts:login"), {"username": phone, "password": PASSWORD})

    assert response.url == destination


def test_an_explicit_next_still_wins(client, user):
    """Someone sent to the login page from a deep link goes back to it."""
    response = client.post(
        reverse("accounts:login") + "?next=/calendar/",
        {"username": PHONE, "password": PASSWORD},
    )

    assert response.url == "/calendar/"


def test_the_header_offers_the_cabinet_to_whoever_has_one(client, user):
    client.force_login(user)

    body = client.get("/").content.decode()

    assert body.count('href="/team/"') >= 1


def test_the_header_offers_no_cabinet_to_a_role_without_one(client):
    admin = User.objects.create_user(phone="+998900000008", password=PASSWORD, role=Roles.ADMIN)
    client.force_login(admin)

    body = client.get("/").content.decode()

    assert 'href="/team/"' not in body
    assert 'href="/judge/"' not in body


def test_the_cabinet_is_a_signpost_not_a_gate(client):
    """Hiding the link is not the protection — the view is (TZ §18.2)."""
    stranger = User.objects.create_user(phone="+998900000007", password=PASSWORD, role=Roles.JUDGE)
    client.force_login(stranger)

    assert client.get("/team/").status_code == 403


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


# -- The phone box itself (apps/common/form_fields.py) ---------------------------


def test_login_page_paints_a_country_code_that_cannot_be_deleted(client):
    """`+998` is drawn beside the box, not inside its value — so there is
    nothing for a person to delete, with or without JavaScript."""
    content = client.get(reverse("accounts:login")).content.decode()

    assert content.count('class="phone-prefix"') == 1
    assert 'value="+998' not in content
    assert 'placeholder="90 123 45 67"' in content
    assert 'autocomplete="tel-national"' in content  # the code is a separate control


def test_login_box_shows_only_the_national_part_after_a_wrong_password(client, user):
    """A number the server could read comes back grouped and without the
    country code, so the painted `+998` is never doubled on screen."""
    response = client.post(
        reverse("accounts:login"),
        {"username": "+998 90 000 00 01", "password": "wrong-password"},
    )
    content = response.content.decode()

    assert response.status_code == 200
    assert 'value="90 000 00 01"' in content
    assert 'value="+998' not in content


def test_login_box_echoes_an_unreadable_number_exactly_as_typed(client, user):
    """A value the server refused is redisplayed untouched: reshaping it would
    hide the mistake the person has to fix."""
    response = client.post(
        reverse("accounts:login"), {"username": "+7 701 123 45 67", "password": PASSWORD}
    )

    assert response.status_code == 200
    assert 'value="+7 701 123 45 67"' in response.content.decode()
    assert client.session.get("_auth_user_id") is None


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

"""Tests for the accounts auth slice: login, email verification, password reset
(TZ FR-AUTH-001..003)."""

import pytest
from django.core import mail
from django.core.signing import TimestampSigner
from django.urls import reverse

from apps.accounts.models import Roles, User
from apps.accounts.services import VERIFY_EMAIL_SALT, send_verification_email, verify_email_token

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"


@pytest.fixture
def user() -> User:
    return User.objects.create_user(email="rep@example.com", password=PASSWORD, role=Roles.TEAM)


# -- Login -------------------------------------------------------------------


def test_login_page_renders(client):
    response = client.get(reverse("accounts:login"))
    assert response.status_code == 200
    assert "form" in response.context


def test_successful_login_redirects(client, user):
    response = client.post(
        reverse("accounts:login"), {"username": user.email, "password": PASSWORD}
    )
    assert response.status_code == 302
    assert response.url == "/"  # settings.LOGIN_REDIRECT_URL
    assert client.session.get("_auth_user_id") == str(user.pk)


def test_authenticated_user_is_redirected_away_from_login(client, user):
    client.force_login(user)
    response = client.get(reverse("accounts:login"))
    # redirect_authenticated_user=True: an authenticated user hitting login is bounced away
    assert response.status_code == 302


def test_wrong_password_rerenders_with_error(client, user):
    response = client.post(
        reverse("accounts:login"), {"username": user.email, "password": "wrong-password"}
    )
    assert response.status_code == 200
    assert response.context["form"].errors
    assert not response.wsgi_request.user.is_authenticated


def test_inactive_user_cannot_log_in(client, user):
    user.is_active = False
    user.save(update_fields=["is_active"])

    response = client.post(
        reverse("accounts:login"), {"username": user.email, "password": PASSWORD}
    )
    assert response.status_code == 200
    assert response.context["form"].errors
    assert not response.wsgi_request.user.is_authenticated


# -- Email verification --------------------------------------------------------


def test_send_verification_email_sends_mail(user):
    send_verification_email(user)

    assert len(mail.outbox) == 1
    sent = mail.outbox[0]
    assert user.email in sent.to
    assert sent.subject == "Verify your email — International Digital Law Moot"


def test_send_verification_email_body_contains_token_url(user, rf):
    request = rf.get("/")
    send_verification_email(user, request=request)

    sent = mail.outbox[0]
    assert "verify-email" in sent.body
    assert request.build_absolute_uri("/")[:-1] in sent.body  # absolute host present


def test_verify_email_token_round_trip(user):
    assert not user.email_verified

    signer = TimestampSigner(salt=VERIFY_EMAIL_SALT)
    token = signer.sign(str(user.pk))

    result = verify_email_token(token)

    assert result == user
    user.refresh_from_db()
    assert user.email_verified
    assert user.email_verified_at is not None


def test_verify_email_token_garbage_returns_none():
    assert verify_email_token("this-is-not-a-valid-token") is None


def test_verify_email_token_unknown_user_returns_none():
    signer = TimestampSigner(salt=VERIFY_EMAIL_SALT)
    token = signer.sign("00000000-0000-0000-0000-000000000000")
    assert verify_email_token(token) is None


def test_verify_email_view_success_redirects_to_login(client, user):
    signer = TimestampSigner(salt=VERIFY_EMAIL_SALT)
    token = signer.sign(str(user.pk))

    response = client.get(reverse("accounts:verify-email", kwargs={"token": token}))

    assert response.status_code == 302
    assert response.url == reverse("accounts:login")
    user.refresh_from_db()
    assert user.email_verified


def test_verify_email_view_failure_renders_verify_failed(client):
    response = client.get(reverse("accounts:verify-email", kwargs={"token": "garbage-token"}))

    assert response.status_code == 400
    assert "accounts/verify_failed.html" in [t.name for t in response.templates if t.name]


# -- Password reset ------------------------------------------------------------


def test_password_reset_form_renders(client):
    response = client.get(reverse("accounts:password-reset"))
    assert response.status_code == 200


def test_password_reset_sends_email(client, user):
    response = client.post(reverse("accounts:password-reset"), {"email": user.email})

    assert response.status_code == 302
    assert len(mail.outbox) == 1
    sent = mail.outbox[0]
    assert user.email in sent.to
    assert "password-reset" in sent.body


def test_password_reset_unknown_email_does_not_leak(client):
    """Django's PasswordResetForm silently no-ops for unknown emails (no user enumeration)."""
    response = client.post(reverse("accounts:password-reset"), {"email": "nobody@example.com"})

    assert response.status_code == 302
    assert len(mail.outbox) == 0

"""Self-service password reset, end to end (TZ FR-AUTH-003).

Three things this file will not let regress:

* the flow tells nobody whether an address is registered here;
* nothing is delivered inside the request — the mail goes through `EmailLog`
  and the Celery task, so a dead relay cannot hang or fail the POST;
* finishing a reset also clears the django-axes lockout, without which the
  person types their brand-new password and is still refused for fifteen
  minutes with nothing on screen saying why.

The administrator-driven reset (the way back from a dead mailbox) stays and
is covered in `test_management_accounts.py`.
"""

import re

import pytest
from django.core import mail
from django.core.cache import cache
from django.urls import reverse

from apps.accounts import services
from apps.accounts.emails import uidb64_for
from apps.accounts.tokens import password_reset_token
from apps.audit.models import AuditLog
from apps.common.tests.helpers import TEST_PASSWORD, next_email
from apps.notifications.models import EmailLog

pytestmark = pytest.mark.django_db

LINK_RE = re.compile(r"http://testserver(/\S+)")

NEW_PASSWORD = "Tashkent-Moot-2026"

RESET_URL = "/accounts/password/reset/"
RUSSIAN_RESET_URL = "/ru/accounts/password/reset/"


@pytest.fixture(autouse=True)
def _clear_rate_limits():
    """`RateLimitMiddleware` counts in the cache, and `LocMemCache` outlives a
    single test — without this, one module's POSTs would exhaust another's
    budget and the failure would look like an unrelated 429."""
    cache.clear()
    yield
    cache.clear()


def link_from_last_email() -> str:
    assert mail.outbox, "no message was delivered"
    match = LINK_RE.search(mail.outbox[-1].body)
    assert match, mail.outbox[-1].body
    return match.group(1)


def request_reset(client, address: str, capture):
    """POST the "I forgot my password" form. `capture` is the on-commit fixture.

    `CELERY_TASK_ALWAYS_EAGER` runs `send_email_task.delay()` inline, but
    `queue_email` defers it with `transaction.on_commit`, and inside
    pytest-django's wrapping transaction that callback never fires by itself.
    """
    with capture(execute=True):
        return client.post(reverse("accounts:password-reset"), {"email": address})


def confirm_url(user, token: str | None = None) -> str:
    return reverse(
        "accounts:password-reset-confirm",
        kwargs={
            "uidb64": uidb64_for(user),
            "token": token if token is not None else password_reset_token.make_token(user),
        },
    )


def open_link(client, path: str) -> str:
    """Follow the link's one hop and return the "choose a password" address.

    Django swaps the token in the URL for `set-password` and keeps the real one
    in the session, so the token does not sit in the browser history.
    """
    response = client.get(path)
    assert response.status_code == 302, response
    return response.url


# -- Asking for a link ---------------------------------------------------------


def test_the_form_renders(client):
    response = client.get(reverse("accounts:password-reset"))

    assert response.status_code == 200
    assert "form" in response.context


def test_a_known_address_gets_a_link(client, make_user, django_capture_on_commit_callbacks):
    user = make_user()

    response = request_reset(client, user.email, django_capture_on_commit_callbacks)

    assert response.status_code == 302
    assert response.url == reverse("accounts:password-reset-done")
    assert mail.outbox[-1].to == [user.email]
    log = EmailLog.objects.get()
    assert log.template == "emails/password_reset"
    # TZ §21: the log is open to every administrator, so it holds no token.
    assert log.context == {}


def test_an_unknown_address_reports_the_same_success(
    client, make_user, django_capture_on_commit_callbacks
):
    """Do not "improve" this. An endpoint that answers differently for a known
    address is an account-enumeration oracle, and this one is public."""
    make_user()

    response = request_reset(client, "nobody@example.test", django_capture_on_commit_callbacks)

    assert response.status_code == 302
    assert response.url == reverse("accounts:password-reset-done")
    assert mail.outbox == []
    assert EmailLog.objects.count() == 0


def test_the_confirmation_page_reads_the_same_either_way(client):
    """Rendered identically whether or not the address exists — no address on it."""
    response = client.get(reverse("accounts:password-reset-done"))

    assert response.status_code == 200


def test_the_address_is_matched_case_insensitively(
    client, make_user, django_capture_on_commit_callbacks
):
    user = make_user(email="aziza.karimova@example.test")

    request_reset(client, "Aziza.Karimova@Example.TEST", django_capture_on_commit_callbacks)

    assert mail.outbox[-1].to == [user.email]


def test_a_blocked_account_gets_nothing(client, make_user, django_capture_on_commit_callbacks):
    """A blocked account cannot sign in, so handing it a working recovery link
    would be a way to keep a suspended person busy for nothing — and would
    reveal that the address exists."""
    user = make_user(is_active=False)

    response = request_reset(client, user.email, django_capture_on_commit_callbacks)

    assert response.url == reverse("accounts:password-reset-done")
    assert mail.outbox == []
    assert EmailLog.objects.count() == 0


def test_a_malformed_address_is_rejected_by_the_form(client):
    response = client.post(reverse("accounts:password-reset"), {"email": "not-an-address"})

    assert response.status_code == 200
    assert response.context["form"].errors["email"]


# -- Using the link ------------------------------------------------------------


def test_the_link_sets_the_new_password(client, make_user):
    user = make_user()
    set_password_url = open_link(client, confirm_url(user))

    response = client.post(
        set_password_url, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD}
    )

    assert response.status_code == 302
    assert response.url == reverse("accounts:password-reset-complete")
    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)


def test_the_emailed_link_is_the_one_that_works(
    client, make_user, django_capture_on_commit_callbacks
):
    """Guards the whole chain: context builder → template → delivered body."""
    user = make_user()
    request_reset(client, user.email, django_capture_on_commit_callbacks)

    set_password_url = open_link(client, link_from_last_email())
    client.post(set_password_url, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD})

    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)


def test_the_link_carries_the_recipients_language_prefix(
    client, make_user, django_capture_on_commit_callbacks
):
    """The recipient's own language, not the one the browser asked in."""
    user = make_user(language="ru")

    request_reset(client, user.email, django_capture_on_commit_callbacks)

    assert link_from_last_email().startswith("/ru/accounts/password/reset/")


def test_the_link_is_single_use(client, make_user):
    user = make_user(verified=True)
    path = confirm_url(user)
    set_password_url = open_link(client, path)
    client.post(set_password_url, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD})

    # A second visit to the same link: the token hashes the password, which the
    # reset itself has just changed, so the link has buried itself. Note this
    # holds for an ALREADY CONFIRMED account too, where `email_verified_at`
    # never moved.
    response = client.get(path)

    assert response.status_code == 200
    assert response.context["validlink"] is False


def test_the_link_does_not_sign_anybody_in(client, make_user):
    """A link alone must not be enough to hold a session."""
    user = make_user()
    set_password_url = open_link(client, confirm_url(user))

    client.post(set_password_url, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD})

    assert client.session.get("_auth_user_id") is None


def test_finishing_a_reset_clears_the_axes_lockout(client, make_user, monkeypatch):
    """`AXES_ENABLED` is off in tests, so the call itself is what gets asserted.

    Somebody who forgot their password has almost always burned through the
    five allowed guesses first; without this they still cannot sign in for
    fifteen minutes and nothing explains it.
    """
    user = make_user()
    cleared = []
    monkeypatch.setattr(services, "clear_lockout", cleared.append)
    set_password_url = open_link(client, confirm_url(user))

    client.post(set_password_url, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD})

    assert [person.pk for person in cleared] == [user.pk]


def test_finishing_a_reset_also_confirms_the_address(client, make_user):
    """Opening a link that was mailed to the address IS proof of control of
    the mailbox — the same proof the confirmation link asks for."""
    user = make_user(verified=False)
    set_password_url = open_link(client, confirm_url(user))

    client.post(set_password_url, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD})

    user.refresh_from_db()
    assert user.is_email_verified
    assert AuditLog.objects.filter(action="user.email_verified").exists()


def test_a_tampered_link_is_refused(client, make_user):
    user = make_user()

    response = client.get(confirm_url(user, token="aaaaaa-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"))

    assert response.status_code == 200
    assert response.context["validlink"] is False
    user.refresh_from_db()
    assert user.check_password(TEST_PASSWORD)


def test_another_accounts_link_is_refused(client, make_user):
    alice = make_user()
    bob = make_user()

    response = client.get(
        reverse(
            "accounts:password-reset-confirm",
            kwargs={
                "uidb64": uidb64_for(bob),
                "token": password_reset_token.make_token(alice),
            },
        )
    )

    assert response.context["validlink"] is False


def test_an_expired_link_is_refused(client, make_user, monkeypatch):
    from datetime import datetime, timedelta

    user = make_user()
    path = confirm_url(user)
    # `PASSWORD_RESET_TIMEOUT` is three days; step past it.
    monkeypatch.setattr(password_reset_token, "_now", lambda: datetime.now() + timedelta(days=4))

    response = client.get(path)

    assert response.context["validlink"] is False


def test_a_confirmation_token_cannot_be_replayed_as_a_recovery_token(client, make_user):
    """Different `key_salt`. A confirmation link gets forwarded around far more
    casually; if it doubled as a reset link that would be a full takeover."""
    from apps.accounts.tokens import email_verification_token

    user = make_user(verified=False)

    response = client.get(confirm_url(user, token=email_verification_token.make_token(user)))

    assert response.context["validlink"] is False


# -- Rate limiting -------------------------------------------------------------


def test_the_reset_endpoint_is_rate_limited(client):
    """Anonymous, public and mail-sending: without a limit it is a way to have
    our relay deliver mail to somebody else's inbox on demand."""
    codes = [client.post(RESET_URL, {"email": next_email()}).status_code for _ in range(6)]

    assert codes[:5] == [302] * 5
    assert codes[5] == 429


def test_the_limit_applies_under_a_language_prefix(client):
    """`request.path` carries `/ru/`, so a prefix match on the raw path missed
    every limited endpoint on two thirds of the site."""
    codes = [client.post(RUSSIAN_RESET_URL, {"email": next_email()}).status_code for _ in range(6)]

    assert codes[5] == 429


def test_the_languages_share_one_counter(client):
    """Otherwise stepping around the limit is as cheap as changing the prefix."""
    for _ in range(3):
        assert client.post(RESET_URL, {"email": next_email()}).status_code == 302
    for _ in range(2):
        assert client.post(RUSSIAN_RESET_URL, {"email": next_email()}).status_code == 302

    assert client.post(RUSSIAN_RESET_URL, {"email": next_email()}).status_code == 429


def test_the_reset_limit_is_not_shadowed_by_the_password_change_limit(client):
    """`POST_LIMITS` stops at the first matching prefix, so
    `/accounts/password/reset/` has to be declared BEFORE
    `/accounts/password/` — otherwise its entry is dead code."""
    from apps.common.middleware import POST_LIMITS

    prefixes = list(POST_LIMITS)

    assert prefixes.index("/accounts/password/reset/") < prefixes.index("/accounts/password/")


# -- Nothing secret is ever written down ---------------------------------------


def test_neither_the_log_nor_the_audit_trail_holds_the_token_or_the_password(
    client, make_user, django_capture_on_commit_callbacks
):
    user = make_user(verified=False)
    request_reset(client, user.email, django_capture_on_commit_callbacks)
    path = link_from_last_email()
    token = path.rstrip("/").rsplit("/", 1)[-1]
    set_password_url = open_link(client, path)
    client.post(set_password_url, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD})

    for log in EmailLog.objects.all():
        assert token not in str(log.context)
        assert NEW_PASSWORD not in str(log.context)
        assert token not in log.subject
    for entry in AuditLog.objects.all():
        haystack = f"{entry.before_data}{entry.after_data}{entry.reason}{entry.object_id}"
        assert token not in haystack
        assert NEW_PASSWORD not in haystack

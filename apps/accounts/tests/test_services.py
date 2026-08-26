"""Unit tests for `apps.accounts.services` and `apps.accounts.tokens`.

The HTTP side lives in `test_email_verification.py` and `test_password_reset.py`;
what is locked down here are the rules those views delegate to, plus the exact
shape of the two token generators — which is the part no page will ever show
you when it silently regresses.
"""

from datetime import datetime, timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.accounts import services
from apps.accounts.models import Roles, User
from apps.accounts.tokens import email_verification_token, password_reset_token
from apps.audit.models import AuditLog
from apps.common.tests.helpers import TEST_PASSWORD, next_email
from apps.notifications.models import EmailLog

pytestmark = pytest.mark.django_db


# -- find_by_email -------------------------------------------------------------


def test_find_by_email_ignores_case_and_padding(make_user):
    user = make_user(email="alice@example.test")

    assert services.find_by_email("  ALICE@Example.TEST ") == user


def test_find_by_email_returns_none_for_an_unknown_or_broken_address(make_user):
    make_user()

    assert services.find_by_email("nobody@example.test") is None
    # Garbage must come back as "no such account", never as an exception —
    # Google sign-in will feed this whatever the provider hands over.
    assert services.find_by_email("not-an-address") is None
    assert services.find_by_email("") is None
    assert services.find_by_email(None) is None


# -- user_from_uidb64 ----------------------------------------------------------


def test_user_from_uidb64_round_trips(make_user):
    from apps.accounts.emails import uidb64_for

    user = make_user()

    assert services.user_from_uidb64(uidb64_for(user)) == user


@pytest.mark.parametrize("broken", ["", "!!!", "Zm9v", "AAAAAAAAAAAAAAAAAAAAAA"])
def test_user_from_uidb64_never_raises_on_a_mangled_link(broken):
    """A truncated copy-paste out of a mail client is an ordinary event."""
    assert services.user_from_uidb64(broken) is None


# -- mark_email_verified -------------------------------------------------------


def test_mark_email_verified_sets_the_timestamp_and_audits(make_user):
    user = make_user(verified=False)

    assert services.mark_email_verified(user, source=services.SOURCE_LINK) is True

    user.refresh_from_db()
    assert user.is_email_verified
    entry = AuditLog.objects.get(action="user.email_verified")
    assert entry.after_data["source"] == services.SOURCE_LINK
    assert entry.after_data["email"] == user.email


def test_mark_email_verified_is_idempotent(make_user):
    """Opening the link twice is success repeated, not a failure."""
    user = make_user(verified=False)
    services.mark_email_verified(user, source=services.SOURCE_LINK)
    first_time = user.email_verified_at

    assert services.mark_email_verified(user, source=services.SOURCE_ADMIN) is False

    user.refresh_from_db()
    assert user.email_verified_at == first_time
    # The audit log stays a list of EVENTS — a no-op writes nothing.
    assert AuditLog.objects.filter(action="user.email_verified").count() == 1


def test_admin_confirmation_records_the_actor_and_the_reason(make_user):
    target = make_user(verified=False)
    admin = make_user(role=Roles.ADMIN)

    services.mark_email_verified(
        target, source=services.SOURCE_ADMIN, actor=admin, reason="mailbox bounced"
    )

    entry = AuditLog.objects.get(action="user.email_verified")
    assert entry.actor == admin
    assert entry.reason == "mailbox bounced"


# -- send_verification_email ---------------------------------------------------


def test_send_verification_email_queues_a_row_with_an_empty_context(make_user):
    """TZ §21: the log is open to every administrator, so it holds no token."""
    user = make_user(verified=False)

    assert services.send_verification_email(user) is True

    log = EmailLog.objects.get()
    assert log.template == "emails/verify_email"
    assert log.context == {}
    assert log.recipient == user.email


def test_send_verification_email_never_raises(make_user, monkeypatch):
    """A dead relay must not turn a successful sign-up into a 500."""
    user = make_user(verified=False)

    def explode(*args, **kwargs):
        raise RuntimeError("broker is on fire")

    monkeypatch.setattr("apps.notifications.email.queue_email", explode)

    assert services.send_verification_email(user) is False


# -- require_verified_email ----------------------------------------------------


def test_require_verified_email_passes_for_a_confirmed_account(make_user):
    assert services.require_verified_email(make_user(verified=True)) is None


def test_require_verified_email_refuses_an_unconfirmed_account(make_user):
    with pytest.raises(services.EmailNotVerified):
        services.require_verified_email(make_user(verified=False))


def test_require_verified_email_refuses_a_missing_user():
    """A team whose representative was deleted must not slip through."""
    with pytest.raises(services.EmailNotVerified):
        services.require_verified_email(None)


def test_email_not_verified_is_a_validation_error_so_cabinets_can_show_it(make_user):
    """Both submit views already relay `ValidationError.messages` to the screen."""
    with pytest.raises(ValidationError) as caught:
        services.require_verified_email(make_user(verified=False))

    assert caught.value.messages


# -- change_email --------------------------------------------------------------


def test_change_email_clears_confirmation_sends_a_link_and_audits(make_user):
    user = make_user(verified=True)
    old_address = user.email

    services.change_email(user, "  NEW.Address@Example.TEST  ")

    user.refresh_from_db()
    assert user.email == "new.address@example.test"
    assert not user.is_email_verified
    log = EmailLog.objects.get(template="emails/verify_email")
    assert log.recipient == "new.address@example.test"
    entry = AuditLog.objects.get(action="user.email_changed")
    assert entry.before_data == {"email": old_address}
    assert entry.after_data == {"email": "new.address@example.test"}


def test_change_email_rejects_an_address_another_account_owns(make_user):
    taken = make_user(email="taken@example.test")
    user = make_user()

    with pytest.raises(ValidationError):
        services.change_email(user, "TAKEN@example.test")

    user.refresh_from_db()
    assert user.email != taken.email


def test_change_email_rejects_the_address_the_account_already_has(make_user):
    user = make_user(verified=True)

    with pytest.raises(ValidationError):
        services.change_email(user, user.email.upper())

    user.refresh_from_db()
    # Confirmation must NOT be dropped by a no-op change.
    assert user.is_email_verified


def test_change_email_rejects_a_malformed_address(make_user):
    user = make_user()

    with pytest.raises(ValidationError):
        services.change_email(user, "not-an-address")


# -- clear_lockout -------------------------------------------------------------


def test_clear_lockout_asks_axes_for_this_address(make_user, monkeypatch):
    user = make_user()
    seen = {}
    monkeypatch.setattr("axes.utils.reset", lambda **kwargs: seen.update(kwargs))

    services.clear_lockout(user)

    assert seen == {"username": user.email}


def test_clear_lockout_survives_axes_being_down(make_user, monkeypatch):
    """Recovery must finish even if the lockout store cannot be reached."""
    user = make_user()

    def explode(**kwargs):
        raise RuntimeError("cache down")

    monkeypatch.setattr("axes.utils.reset", explode)

    assert services.clear_lockout(user) is None


# -- Tokens --------------------------------------------------------------------


def test_the_two_generators_do_not_accept_each_others_tokens(make_user):
    """Different `key_salt` — otherwise a forwarded confirmation link would
    double as a password reset link, which is a full account takeover."""
    user = make_user(verified=False)

    verification = email_verification_token.make_token(user)
    recovery = password_reset_token.make_token(user)

    assert email_verification_token.check_token(user, verification)
    assert not password_reset_token.check_token(user, verification)
    assert password_reset_token.check_token(user, recovery)
    assert not email_verification_token.check_token(user, recovery)


def test_a_verification_token_survives_signing_in_and_a_password_change(make_user):
    """Django's own generator hashes `last_login` and `password`; ours does not.

    Somebody who signs up, does not see the mail for an hour, signs in
    meanwhile and only then opens the link would otherwise find it dead with
    nothing on screen explaining why.
    """
    user = make_user(verified=False)
    token = email_verification_token.make_token(user)

    user.last_login = timezone.now()
    user.set_password("a-completely-different-password")
    user.save()

    assert email_verification_token.check_token(user, token)


def test_a_verification_token_dies_once_the_address_is_confirmed(make_user):
    """Single use comes from `email_verified_at` moving, nothing else."""
    user = make_user(verified=False)
    token = email_verification_token.make_token(user)

    services.mark_email_verified(user, source=services.SOURCE_LINK)

    assert not email_verification_token.check_token(user, token)


def test_a_verification_token_dies_when_the_address_changes(make_user):
    """Wanted: a link that confirms an address the person already replaced
    would confirm the wrong thing."""
    user = make_user(verified=False)
    token = email_verification_token.make_token(user)

    user.email = next_email()
    user.save(update_fields=["email"])

    assert not email_verification_token.check_token(user, token)


def test_a_recovery_token_survives_signing_in(make_user):
    """Remembering the password and signing in must not kill the waiting link."""
    user = make_user()
    token = password_reset_token.make_token(user)

    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])

    assert password_reset_token.check_token(user, token)


def test_a_recovery_token_dies_the_moment_it_is_spent(make_user):
    """The reset generator DOES hash the password, unlike the base class.

    Leaning on `email_verified_at` alone would only make the link single-use
    for accounts that were still unconfirmed when it was issued; an already
    confirmed account would keep a live link for the full three days.
    """
    user = make_user(verified=True)
    token = password_reset_token.make_token(user)

    user.set_password("brand-new-password-42")
    user.save(update_fields=["password"])

    assert not password_reset_token.check_token(user, token)


def test_a_token_is_refused_for_another_account(make_user):
    alice = make_user(verified=False)
    bob = make_user(verified=False)

    assert not email_verification_token.check_token(bob, email_verification_token.make_token(alice))


def test_a_token_expires(make_user, monkeypatch):
    user = make_user(verified=False)
    token = email_verification_token.make_token(user)

    # `PASSWORD_RESET_TIMEOUT` is three days; step past it.
    monkeypatch.setattr(
        email_verification_token, "_now", lambda: datetime.now() + timedelta(days=4)
    )

    assert not email_verification_token.check_token(user, token)


def test_a_token_carries_no_readable_address(make_user):
    """The reason this is a hash and not `signing.dumps`.

    A signed payload is readable base64, so the address would sit in the
    nginx access log and in the `Referer` header of every asset the landing
    page loads. A hash can only be checked, never read.
    """
    user = User.objects.create_user(
        email="readable.person@example.test", password=TEST_PASSWORD, role=Roles.TEAM
    )

    token = email_verification_token.make_token(user)

    assert "readable" not in token
    assert "example" not in token
    for chunk in ("cmVhZGFibGU", "ZXhhbXBsZQ"):  # base64 of "readable" / "example"
        assert chunk not in token

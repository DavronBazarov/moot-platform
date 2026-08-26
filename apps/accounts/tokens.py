"""Signed links for email confirmation and password recovery (FR-AUTH-002/003).

**Why a keyed hash and not `signing.TimestampSigner`.** Signing is not
encryption. `signing.dumps({"email": …})` produces readable base64, so the
address would travel in cleartext inside the URL — and a URL is the least
private part of a web request: it lands in the nginx access log, in the
browser history, and in the `Referer` header of every asset the landing page
pulls. A `PasswordResetTokenGenerator` hash leaks nothing at all: it can only
be *checked* against a user we already looked up by primary key.

**Why the salts differ from Django's.** `key_salt` is mixed into the HMAC, so
two generators with different salts produce tokens that are useless to each
other. Without that, a confirmation link — which a person forwards around far
more casually than a reset link — could be replayed against
`/accounts/password/reset/<uidb64>/<token>/` and hand over the account.

**What goes into the hash, and what deliberately does not.** Django's own
generator hashes `user.password` and `user.last_login`, which makes its tokens
die the moment anything about the session changes. That is right for a reset
link and wrong for a confirmation link: somebody who signs up, does not see
the mail for an hour, signs in meanwhile and *then* opens the link would find
it silently dead, with nothing on screen explaining why. So the shared base
hashes only `user.pk`, `user.email` and `user.email_verified_at`:

* a confirmation link stops working once the address is confirmed
  (`email_verified_at` moves from `None` to a timestamp) — that is where
  single use comes from;
* it also stops working when the address itself changes, which is wanted: a
  link that confirms an address the person has already replaced would confirm
  the wrong thing.
"""

from __future__ import annotations

from django.contrib.auth.tokens import PasswordResetTokenGenerator


class EmailBoundTokenGenerator(PasswordResetTokenGenerator):
    """Base: a token bound to *the address*, not to the session or the password."""

    def _make_hash_value(self, user, timestamp: int) -> str:
        # `email_verified_at` is `None` before confirmation and a timestamp
        # afterwards, so `str()` of it differs — that is the single-use hinge.
        return f"{user.pk}{user.email}{user.email_verified_at}{timestamp}"


class EmailVerificationTokenGenerator(EmailBoundTokenGenerator):
    """Confirms that the mailbox on file really belongs to the account."""

    key_salt = "apps.accounts.tokens.EmailVerificationTokenGenerator"


class AccountPasswordResetTokenGenerator(EmailBoundTokenGenerator):
    """Recovery link for somebody who cannot sign in.

    It inherits everything above — in particular it does NOT hash
    `last_login`, so a person who requests a link, then remembers the password
    and signs in, still has a working link waiting in the mailbox.

    It DOES hash `user.password`, and that is the one deliberate difference
    from the base. A recovery link has to stop working the instant it is
    spent, in every case; leaning on `email_verified_at` alone would only
    cover accounts that were still unconfirmed when the link was issued, and
    would leave an already-confirmed account with a link that stays live for
    the full `PASSWORD_RESET_TIMEOUT` (three days) and can be replayed by
    anyone who later reaches the mailbox archive. The password hash changes on
    the very reset the link performs, so the link buries itself.
    """

    key_salt = "apps.accounts.tokens.AccountPasswordResetTokenGenerator"

    def _make_hash_value(self, user, timestamp: int) -> str:
        return f"{super()._make_hash_value(user, timestamp)}{user.password}"


# Module-level singletons — the views, the services and the email context
# builders must all use the same instance, or the tokens will not match.
email_verification_token = EmailVerificationTokenGenerator()
password_reset_token = AccountPasswordResetTokenGenerator()

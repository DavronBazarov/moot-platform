"""The two account mails that carry a live token (FR-AUTH-002/003).

Neither of them may put its link into `EmailLog.context`: the log is readable
by every administrator at `/management/emails/`, and a stored link is a stored
credential (TZ §21). So the row is written with an EMPTY context and the link
is minted here, at delivery time, from `log.user` — the token never touches
the database and never rides in the broker payload either.

The link is built inside `translation.override(log.language)` so it already
carries `/ru/` or `/en/` when the recipient reads in one of those languages.
That matters for more than looks: without the prefix,
`PreferredLanguageRedirectMiddleware` would bounce the request to the
prefixed address, and a redirect on a one-shot link is an extra chance to
lose it (link scanners and mail clients follow redirects unevenly).
"""

from __future__ import annotations

from django.conf import settings
from django.urls import reverse
from django.utils import translation
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.utils.translation import gettext_lazy as _

from apps.accounts.tokens import email_verification_token, password_reset_token
from apps.notifications.email import register_context_builder

VERIFY_EMAIL_TEMPLATE = "emails/verify_email"
PASSWORD_RESET_TEMPLATE = "emails/password_reset"  # noqa: S105 — a template name

# Lazy on purpose: `queue_email` resolves the subject inside
# `translation.override(recipient_language)`, so the person gets it in their
# own language and not in the language of whoever triggered the event.
VERIFY_EMAIL_SUBJECT = _("Confirm your email address — International Digital Law Moot")
PASSWORD_RESET_SUBJECT = _("Reset your password — International Digital Law Moot")


def uidb64_for(user) -> str:
    """`user.pk` in the URL-safe base64 form Django's own reset views expect."""
    return urlsafe_base64_encode(force_bytes(user.pk))


def link_lifetime_days() -> int:
    """How long both links stay valid, in whole days (for the mail body)."""
    return max(1, settings.PASSWORD_RESET_TIMEOUT // (60 * 60 * 24))


def _absolute(path: str) -> str:
    return f"{settings.SITE_BASE_URL}{path}"


@register_context_builder(VERIFY_EMAIL_TEMPLATE)
def build_verify_email_context(log) -> dict:
    user = log.user
    if user is None:
        # The account was deleted between queueing and delivery. Rendering an
        # empty link is better than a 500 in the worker, which would retry
        # five times and then alert an administrator about nothing.
        return {"verify_url": "", "expires_days": link_lifetime_days()}
    with translation.override(log.language):
        path = reverse(
            "accounts:verify-email",
            kwargs={"uidb64": uidb64_for(user), "token": email_verification_token.make_token(user)},
        )
    return {"verify_url": _absolute(path), "expires_days": link_lifetime_days()}


@register_context_builder(PASSWORD_RESET_TEMPLATE)
def build_password_reset_context(log) -> dict:
    user = log.user
    if user is None:
        return {"reset_url": "", "expires_days": link_lifetime_days()}
    with translation.override(log.language):
        path = reverse(
            "accounts:password-reset-confirm",
            kwargs={"uidb64": uidb64_for(user), "token": password_reset_token.make_token(user)},
        )
    return {"reset_url": _absolute(path), "expires_days": link_lifetime_days()}

"""Business logic for the accounts app: email verification (FR-AUTH-002)."""

from django.core.mail import send_mail
from django.core.signing import BadSignature, TimestampSigner
from django.http import HttpRequest
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.translation import gettext as _

from apps.accounts.models import User

VERIFY_EMAIL_SALT = "email-verify"


def send_verification_email(user: User, request: HttpRequest | None = None) -> None:
    """Send a one-time email-verification link to `user` (FR-AUTH-002).

    The token is a `TimestampSigner`-signed value of `str(user.pk)`, so it carries
    no state beyond what can be re-derived from the signature itself.
    """
    signer = TimestampSigner(salt=VERIFY_EMAIL_SALT)
    token = signer.sign(str(user.pk))
    path = reverse("accounts:verify-email", kwargs={"token": token})
    verify_url = request.build_absolute_uri(path) if request is not None else path

    message = render_to_string(
        "emails/verify_email.txt",
        {"user": user, "verify_url": verify_url},
    )
    send_mail(
        subject=_("Verify your email") + " — International Digital Law Moot",
        message=message,
        from_email=None,
        recipient_list=[user.email],
    )


def verify_email_token(token: str, max_age: int = 60 * 60 * 48) -> User | None:
    """Validate `token` and mark the corresponding user's email as verified.

    Returns the verified `User` on success, or `None` if the token is malformed,
    expired, or does not correspond to an existing user. `SignatureExpired` is a
    subclass of `BadSignature`, so catching the latter covers both.
    """
    signer = TimestampSigner(salt=VERIFY_EMAIL_SALT)
    try:
        user_pk = signer.unsign(token, max_age=max_age)
        user = User.objects.get(pk=user_pk)
    except (BadSignature, User.DoesNotExist):
        return None

    user.mark_email_verified()
    return user

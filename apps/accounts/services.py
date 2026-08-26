"""Account business operations: confirmation, address changes, recovery.

Views orchestrate HTTP, services hold the rules (CLAUDE.md, architecture).
That split is load-bearing here rather than decorative: the "an unconfirmed
address may not submit an application" rule has three doors into it — the
team cabinet, the judge cabinet and the seed/management code — and a check
that lives in a view guards exactly one of them.
"""

from __future__ import annotations

import logging

from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlsafe_base64_decode
from django.utils.translation import gettext as _

from apps.accounts.models import User
from apps.audit.services import log_action
from apps.common.email import normalize_email

logger = logging.getLogger(__name__)

# `mark_email_verified(source=…)` — recorded in the audit entry so a later
# reader can tell a self-service confirmation from an administrator's decision.
SOURCE_LINK = "link"
SOURCE_PASSWORD_RESET = "password_reset"  # noqa: S105 — an audit label
SOURCE_ADMIN = "admin"


class EmailNotVerified(ValidationError):
    """Raised when an unconfirmed account tries to submit an application.

    A `ValidationError` subclass on purpose: both cabinets already catch
    `ValidationError` around their submit calls and relay `exc.messages`, so
    the reason reaches the screen instead of becoming a 500.
    """

    def __init__(self, message: str | None = None) -> None:
        super().__init__(
            message
            or _(
                "Confirm your email address before submitting the application. "
                "Open your cabinet to resend the confirmation link."
            )
        )


# -- Lookup -------------------------------------------------------------------


def find_by_email(raw: str | None) -> User | None:
    """The account behind an address, or `None` — case- and spacing-insensitive.

    A plain `=` IS the case-insensitive comparison here: `normalize_email`
    lower-cases the input and a database `CheckConstraint` guarantees the
    stored side is lower-case too. Writing `__iexact` would quietly paper over
    a row that had somehow skipped normalization.

    Google sign-in will call this next: it receives an already-lower-cased
    address from the provider and must find the existing account rather than
    create a second one.
    """
    try:
        address = normalize_email(raw)
    except ValidationError:
        return None
    return User.objects.filter(email=address).first()


def user_from_uidb64(uidb64: str) -> User | None:
    """Decode the `uidb64` half of a token link. Never raises."""
    try:
        pk = urlsafe_base64_decode(uidb64).decode()
        return User.objects.get(pk=pk)
    except (TypeError, ValueError, OverflowError, ValidationError, User.DoesNotExist):
        # A tampered link is an ordinary event, not an incident: it is what a
        # truncated copy-paste out of a mail client looks like.
        return None


def post_verify_redirect(user: User) -> str:
    """Where a person lands right after confirming: their own work, or home."""
    cabinet = getattr(user, "cabinet", None)
    return cabinet["url"] if cabinet else reverse("home")


# -- Lockout ------------------------------------------------------------------


def clear_lockout(user: User) -> None:
    """Drop django-axes' failed-attempt record for this account.

    Called from all three recovery paths — the administrator's reset, the
    administrator's unblock, and the self-service reset confirmation. The last
    one matters most and is the least obvious: somebody who has forgotten
    their password has almost always burned through `AXES_FAILURE_LIMIT`
    guesses first. Without this they finish the reset, type the brand-new
    password, and are still refused for fifteen minutes with a message that
    says nothing about a lockout.
    """
    from axes.utils import reset as axes_reset

    try:
        axes_reset(username=user.email)
    except Exception:  # noqa: BLE001 — axes being down must not abort recovery
        logger.exception("Could not reset axes lockout for user %s", user.pk)


# -- Confirmation -------------------------------------------------------------


def mark_email_verified(
    user: User,
    *,
    source: str,
    actor: User | None = None,
    reason: str = "",
    request=None,
) -> bool:
    """Confirm the address. Returns `False` if it already was — not an error.

    Idempotence is the point: a person who opens the link twice, or an
    administrator who confirms an address the person has just confirmed
    themselves, must see a calm "already done", not a failure. Only a real
    change is written to the audit log, so the log stays a list of events.
    """
    if user.is_email_verified:
        return False
    user.email_verified_at = timezone.now()
    user.save(update_fields=["email_verified_at", "updated_at"])
    log_action(
        actor=actor if actor is not None else user,
        action="user.email_verified",
        obj=user,
        after={"email": user.email, "source": source},
        reason=reason,
        request=request,
    )
    return True


def send_verification_email(user: User, request=None) -> bool:
    """Queue a confirmation link. NEVER raises — returns whether it was queued.

    A dead relay, a broken template or a full disk must not turn a successful
    sign-up into a 500: the account exists, the person is signed in, and they
    can ask for the link again from their cabinet. Everything that could throw
    is therefore swallowed here and only logged.
    """
    try:
        from apps.accounts.emails import VERIFY_EMAIL_SUBJECT, VERIFY_EMAIL_TEMPLATE
        from apps.notifications.email import queue_email

        # The context stays EMPTY: the link is minted at delivery time by the
        # registered context builder, so no token is ever stored (TZ §21).
        log = queue_email(user, VERIFY_EMAIL_SUBJECT, template=VERIFY_EMAIL_TEMPLATE)
    except Exception:  # noqa: BLE001 — see the docstring
        logger.exception("Could not queue a verification email for user %s", user.pk)
        return False
    return log is not None


def require_verified_email(user: User | None) -> None:
    """The invariant behind FR-AUTH-002. Raises `EmailNotVerified`.

    An unconfirmed person CAN sign in and CAN fill the application in; what
    they cannot do is submit it. Blocking the login instead would have cost
    more than it bought: the resend endpoint would have to be anonymous, and
    an anonymous resend form tells a stranger whether an address is registered
    here. It would also leave somebody who mistyped their own address with no
    way back at all, whereas inside the cabinet they can simply correct it.
    """
    if user is None or not user.is_email_verified:
        raise EmailNotVerified


def change_email(user: User, new_email: str, *, actor: User | None = None, request=None) -> User:
    """Move the account to a new address and start confirmation over.

    The caller MUST have re-checked the current password first (the forms do);
    without that, a stolen session turns into permanent account theft by
    simply moving the recovery address somewhere the thief controls.

    Confirmation is cleared on purpose — the new address is unproven, and the
    old confirmation said nothing about it.
    """
    address = normalize_email(new_email)
    if address == user.email:
        raise ValidationError(_("This is already your email address."))
    # A plain `=` IS the case-insensitive comparison — see `find_by_email`.
    if User.objects.filter(email=address).exclude(pk=user.pk).exists():
        raise ValidationError(_("An account with this email address already exists."))

    before = user.email
    user.email = address
    user.email_verified_at = None
    user.save(update_fields=["email", "email_verified_at", "updated_at"])
    log_action(
        actor=actor if actor is not None else user,
        action="user.email_changed",
        obj=user,
        before={"email": before},
        after={"email": address},
        request=request,
    )
    send_verification_email(user, request=request)
    return user


# -- Google Sign-In -----------------------------------------------------------

# `mark_email_verified(source=…)` uchun: Google'ning tasdig'i bizning
# havolamizdan KUCHLIROQ — u pochta qutisini o'zi boshqaradi.
SOURCE_GOOGLE = "google"


class GoogleSignInRefused(Exception):
    """Google autentifikatsiyasi o'tdi, lekin hisobga kirishga ruxsat yo'q.

    `reason` — BARQAROR kod (tarjima qilingan matn emas): u auditga yoziladi
    va u yerda solishtiriladi. Ekranga chiqadigan matn `message` da.
    """

    def __init__(self, reason: str, message: str) -> None:
        self.reason = reason
        self.message = message
        super().__init__(reason)


def sign_in_with_google(email: str, google_sub: str, *, request=None) -> User:
    """Mavjud hisobni topadi va uni kirishga tayyorlaydi.

    HECH QACHON yangi hisob OCHMAYDI. Rolni (jamoa vakili / hakam /
    administrator) faqat tashkilotchi bera oladi, OAuth provayderi emas —
    shuning uchun noma'lum manzil rad etiladi.
    """
    from apps.audit.services import log_action

    user = find_by_email(email)
    if user is None:
        log_action(
            actor=None,
            action="auth.google_login_denied",
            obj=None,
            after={"reason": "unknown_email"},
            request=request,
        )
        raise GoogleSignInRefused(
            "unknown_email",
            _(
                "No account is linked to this Google address. "
                "Please register in the usual way first."
            ),
        )

    # `django.contrib.auth.login()` `is_active` ni TEKSHIRMAYDI — u tekshiruv
    # `ModelBackend.user_can_authenticate()` ichida, biz esa `authenticate()`
    # ni chaqirmaymiz. Ya'ni busiz bloklangan foydalanuvchi Google orqali
    # kirib ketardi, holbuki `/accounts/login/` uni to'g'ri rad etadi.
    if not user.is_active:
        log_action(
            actor=user,
            action="auth.google_login_denied",
            obj=user,
            after={"reason": "inactive"},
            request=request,
        )
        raise GoogleSignInRefused(
            "inactive",
            _("This account has been blocked. Contact the Organizing Committee."),
        )

    # Gmail manzillari qayta ishlatilmaydi, LEKIN Google Workspace manzilini
    # domen administratori boshqa odamga bera oladi — bizning auditoriya esa
    # aynan universitet pochtalari. `sub` bo'lmasa, qayta berilgan manzil
    # parolsiz to'liq hisob egallashga olib kelardi.
    if user.google_sub and user.google_sub != google_sub:
        log_action(
            actor=user,
            action="auth.google_login_denied",
            obj=user,
            # To'liq `sub` YOZILMAYDI (TZ §21) — faqat oxirgi belgilari.
            after={"reason": "sub_mismatch", "sub_suffix": google_sub[-6:]},
            request=request,
        )
        raise GoogleSignInRefused(
            "sub_mismatch",
            _(
                "This address belongs to a different Google account. "
                "Contact the Organizing Committee."
            ),
        )

    if not user.google_sub:
        user.google_sub = google_sub
        user.save(update_fields=["google_sub", "updated_at"])

    # Google pochta qutisiga egalikni ISBOTLADI — bu bizning havolamizdan
    # kuchliroq dalil. Manzilini tasdiqlamay qolgan odam shu yo'l bilan ham
    # to'siqdan chiqadi.
    mark_email_verified(user, source=SOURCE_GOOGLE, request=request)

    # Parolini unutib, bir necha marta xato kiritgan odam Google bilan
    # kirganda blok qolib ketmasin — aks holda u keyin parol bilan kira
    # olmaydi va sababini hech qayerda ko'rmaydi.
    clear_lockout(user)

    log_action(
        actor=user,
        action="auth.google_login",
        obj=user,
        after={"email": user.email, "sub_suffix": google_sub[-6:]},
        request=request,
    )
    return user

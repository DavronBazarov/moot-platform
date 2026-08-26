"""Email confirmation, end to end (TZ FR-AUTH-002).

The shape of the feature this file locks down:

* signing up leaves the address UNCONFIRMED and the person SIGNED IN;
* an unconfirmed account can do everything except submit its application;
* the link is single use, dies with the address, and survives a password
  change — the last one is what tells `apps.accounts.tokens` apart from
  Django's own generator;
* the link is never stored anywhere, in the mail log or in the audit log.
"""

import re

import pytest
from django.core import mail
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone

from apps.accounts.emails import uidb64_for
from apps.accounts.models import Roles, User
from apps.accounts.tokens import email_verification_token
from apps.audit.models import AuditLog
from apps.common.tests.helpers import TEST_PASSWORD, next_email
from apps.competitions.services import create_season_with_defaults
from apps.judges import services as judge_services
from apps.judges.models import JudgeDocument, JudgeProfile
from apps.notifications.models import EmailLog
from apps.teams import services as team_services
from apps.teams.models import Team, TeamMember

pytestmark = pytest.mark.django_db

# Only the path is taken: `SITE_BASE_URL` is `http://testserver` under the test
# settings, which is exactly what the test client answers on.
LINK_RE = re.compile(r"http://testserver(/\S+)")

NEW_PASSWORD = "Tashkent-Moot-2026"


@pytest.fixture(autouse=True)
def _clear_rate_limits():
    """`RateLimitMiddleware` counts in the cache, and `LocMemCache` outlives a
    single test — without this, one module's POSTs would exhaust another's
    budget and the failure would look like an unrelated 429."""
    cache.clear()
    yield
    cache.clear()


def link_from_last_email() -> str:
    """The path out of the plain-text body of the most recent message."""
    assert mail.outbox, "no message was delivered"
    match = LINK_RE.search(mail.outbox[-1].body)
    assert match, mail.outbox[-1].body
    return match.group(1)


def verify_url(user: User, token: str | None = None) -> str:
    return reverse(
        "accounts:verify-email",
        kwargs={
            "uidb64": uidb64_for(user),
            "token": token if token is not None else email_verification_token.make_token(user),
        },
    )


# -- Sign-up ------------------------------------------------------------------


def signup_payload(address: str) -> dict:
    return {
        "email": address,
        "first_name": "Aziza",
        "last_name": "Karimova",
        "password1": TEST_PASSWORD,
        "password2": TEST_PASSWORD,
    }


# `CELERY_TASK_ALWAYS_EAGER` runs `send_email_task.delay()` inline, but
# `queue_email` defers it with `transaction.on_commit`, and inside pytest-django's
# wrapping transaction that callback never fires on its own. Every test that
# looks at `mail.outbox` therefore goes through this fixture.
def test_signup_leaves_the_account_unverified_and_sends_a_link(
    client, django_capture_on_commit_callbacks
):
    address = next_email()

    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(reverse("teams:signup"), signup_payload(address))

    assert response.status_code == 302
    user = User.objects.get(email=address)
    assert not user.is_email_verified
    # Signed in all the same: the cabinet is where a mistyped address gets fixed.
    assert client.session.get("_auth_user_id") == str(user.pk)
    assert mail.outbox[-1].to == [address]
    assert EmailLog.objects.filter(template="emails/verify_email").exists()


def test_signup_message_names_the_address_the_link_went_to(client):
    """The last moment a typo is still cheap to notice."""
    address = next_email()

    response = client.post(reverse("teams:signup"), signup_payload(address), follow=True)

    assert any(address in str(message) for message in response.context["messages"])


def test_judge_signup_also_leaves_the_account_unverified(
    client, django_capture_on_commit_callbacks
):
    address = next_email()

    with django_capture_on_commit_callbacks(execute=True):
        client.post(reverse("judges:signup"), signup_payload(address))

    user = User.objects.get(email=address)
    assert not user.is_email_verified
    assert mail.outbox[-1].to == [address]


def test_an_unverified_person_can_still_sign_in(client, make_user):
    """Blocking the login would force an ANONYMOUS resend endpoint, which tells
    a stranger whether an address is registered here."""
    user = make_user(verified=False)

    response = client.post(
        reverse("accounts:login"), {"username": user.email, "password": TEST_PASSWORD}
    )

    assert response.status_code == 302
    assert client.session.get("_auth_user_id") == str(user.pk)


# -- The link -----------------------------------------------------------------


def test_the_link_confirms_the_address(client, make_user):
    user = make_user(verified=False)

    response = client.get(verify_url(user))

    assert response.status_code == 302
    user.refresh_from_db()
    assert user.is_email_verified


def test_the_emailed_link_is_the_one_that_works(
    client, make_user, django_capture_on_commit_callbacks
):
    """Guards the whole chain: context builder → template → delivered body."""
    from apps.accounts.services import send_verification_email

    user = make_user(verified=False)
    with django_capture_on_commit_callbacks(execute=True):
        send_verification_email(user)

    client.get(link_from_last_email())

    user.refresh_from_db()
    assert user.is_email_verified


def test_the_link_carries_the_recipients_language_prefix(
    make_user, django_capture_on_commit_callbacks
):
    """Built under `translation.override(log.language)`, not under whatever
    language the browser that triggered the event happened to use.

    Without the prefix, `PreferredLanguageRedirectMiddleware` bounces the
    request to the prefixed address — and a redirect on a one-shot link is an
    extra chance to lose it, since link scanners and mail clients follow
    redirects unevenly.
    """
    from apps.accounts.services import send_verification_email

    user = make_user(verified=False, language="ru")

    with django_capture_on_commit_callbacks(execute=True):
        send_verification_email(user)

    assert link_from_last_email().startswith("/ru/accounts/verify/")


def test_the_link_is_single_use(client, make_user):
    user = make_user(verified=False)
    url = verify_url(user)
    client.get(url)
    user.refresh_from_db()
    confirmed_at = user.email_verified_at

    # Second click: the token no longer matches, because `email_verified_at`
    # is part of the hash. That is where single use comes from.
    assert not email_verification_token.check_token(user, url.rstrip("/").rsplit("/", 1)[-1])
    response = client.get(url)

    # ... and yet the person sees a calm "already confirmed", not an error.
    assert response.status_code == 302
    user.refresh_from_db()
    assert user.email_verified_at == confirmed_at


def test_an_already_confirmed_link_is_not_an_error(client, make_user):
    user = make_user(verified=False)
    url = verify_url(user)
    client.get(url)

    response = client.get(url, follow=True)

    assert response.status_code == 200
    assert "accounts/email_verify_invalid.html" not in [t.name for t in response.templates]


def test_the_link_survives_a_password_change(client, make_user):
    """The reason `_make_hash_value` skips `user.password` and `last_login`.

    Somebody who signs up, waits for the mail, signs in and changes their
    password meanwhile would otherwise find the link silently dead — with
    nothing on the screen able to explain it.
    """
    user = make_user(verified=False)
    url = verify_url(user)

    user.set_password(NEW_PASSWORD)
    user.last_login = timezone.now()
    user.save()

    client.get(url)

    user.refresh_from_db()
    assert user.is_email_verified


def test_a_tampered_token_is_refused(client, make_user):
    user = make_user(verified=False)

    response = client.get(verify_url(user, token="aaaaaa-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"))

    assert "accounts/email_verify_invalid.html" in [t.name for t in response.templates]
    user.refresh_from_db()
    assert not user.is_email_verified


def test_another_accounts_token_is_refused(client, make_user):
    alice = make_user(verified=False)
    bob = make_user(verified=False)

    response = client.get(
        reverse(
            "accounts:verify-email",
            kwargs={
                "uidb64": uidb64_for(bob),
                "token": email_verification_token.make_token(alice),
            },
        )
    )

    assert "accounts/email_verify_invalid.html" in [t.name for t in response.templates]
    bob.refresh_from_db()
    assert not bob.is_email_verified


def test_an_expired_token_is_refused(client, make_user, monkeypatch):
    from datetime import datetime, timedelta

    user = make_user(verified=False)
    url = verify_url(user)
    # `PASSWORD_RESET_TIMEOUT` is three days; step past it.
    monkeypatch.setattr(
        email_verification_token, "_now", lambda: datetime.now() + timedelta(days=4)
    )

    response = client.get(url)

    assert "accounts/email_verify_invalid.html" in [t.name for t in response.templates]
    user.refresh_from_db()
    assert not user.is_email_verified


def test_a_link_for_an_unknown_account_is_refused(client):
    response = client.get(
        reverse("accounts:verify-email", kwargs={"uidb64": "bogus", "token": "bogus-token"})
    )

    assert "accounts/email_verify_invalid.html" in [t.name for t in response.templates]


# -- Status page and resend ----------------------------------------------------


def test_status_page_requires_a_signed_in_person(client):
    response = client.get(reverse("accounts:verify-email-status"))

    assert response.status_code == 302
    assert response.url.startswith(reverse("accounts:login"))


def test_status_page_shows_the_address_and_its_state(client, make_user):
    user = make_user(verified=False)
    client.force_login(user)

    response = client.get(reverse("accounts:verify-email-status"))

    assert response.status_code == 200
    assert user.email in response.content.decode()


def test_resend_requires_a_signed_in_person(client):
    """An anonymous resend form would answer differently for a registered and
    an unregistered address — an account-enumeration oracle on a public page."""
    response = client.post(reverse("accounts:verify-email-resend"))

    assert response.status_code == 302
    assert response.url.startswith(reverse("accounts:login"))
    assert EmailLog.objects.count() == 0


def test_resend_queues_another_link(client, make_user, django_capture_on_commit_callbacks):
    user = make_user(verified=False)
    client.force_login(user)

    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(reverse("accounts:verify-email-resend"))

    assert response.status_code == 302
    assert mail.outbox[-1].to == [user.email]


def test_resend_is_rate_limited(client, make_user):
    """The endpoint has our relay deliver mail on demand — five an hour per IP."""
    user = make_user(verified=False)
    client.force_login(user)
    url = reverse("accounts:verify-email-resend")

    codes = [client.post(url).status_code for _ in range(6)]

    assert codes[:5] == [302] * 5
    assert codes[5] == 429


# -- Changing the address ------------------------------------------------------


def change_url() -> str:
    return reverse("accounts:email-change")


def test_changing_the_address_clears_confirmation_and_sends_a_new_link(
    client, make_user, django_capture_on_commit_callbacks
):
    user = make_user(verified=True)
    client.force_login(user)
    new_address = next_email()

    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(
            change_url(), {"email": new_address, "current_password": TEST_PASSWORD}
        )

    assert response.status_code == 302
    user.refresh_from_db()
    assert user.email == new_address
    assert not user.is_email_verified
    assert mail.outbox[-1].to == [new_address]
    assert AuditLog.objects.filter(action="user.email_changed").exists()


def test_changing_the_address_requires_the_current_password(client, make_user):
    """Without this, a stolen session becomes permanent account theft: move the
    recovery address, ask for a reset link, and the owner is locked out."""
    user = make_user(verified=True)
    original = user.email
    client.force_login(user)

    response = client.post(
        change_url(), {"email": next_email(), "current_password": "not-the-password"}
    )

    assert response.status_code == 400
    user.refresh_from_db()
    assert user.email == original
    assert user.is_email_verified


def test_changing_the_address_rejects_one_another_account_owns(client, make_user):
    taken = make_user(email="taken@example.test")
    user = make_user(verified=True)
    client.force_login(user)

    # Mixed case on purpose: the stored side is lower-cased by a database
    # constraint, so a plain `=` IS the case-insensitive comparison.
    response = client.post(
        change_url(), {"email": "TAKEN@Example.TEST", "current_password": TEST_PASSWORD}
    )

    assert response.status_code == 400
    user.refresh_from_db()
    assert user.email != taken.email
    assert user.is_email_verified


def test_changing_the_address_requires_a_signed_in_person(client):
    response = client.post(change_url(), {"email": next_email(), "current_password": TEST_PASSWORD})

    assert response.status_code == 302
    assert response.url.startswith(reverse("accounts:login"))


# -- The gate: an unconfirmed account may not submit ---------------------------


@pytest.fixture
def season():
    return create_season_with_defaults(name="Season 2026", year=2026, slug="season-2026")


def make_team(season, rep: User) -> Team:
    team = Team.objects.create(
        season=season, name="Team Alpha", representative_user=rep, consent_confirmed=True
    )
    for index in range(2):
        TeamMember.objects.create(
            team=team,
            first_name=f"Name{index}",
            last_name=f"Surname{index}",
            email=next_email("member"),
        )
    return team


def test_an_unverified_representative_cannot_submit(season, make_user):
    from apps.accounts.services import EmailNotVerified

    team = make_team(season, make_user(verified=False))

    with pytest.raises(EmailNotVerified):
        team_services.submit_team(team, actor=team.representative_user)

    team.refresh_from_db()
    assert team.status == "draft"


def test_a_verified_representative_can_submit(season, make_user):
    team = make_team(season, make_user(verified=True))

    team_services.submit_team(team, actor=team.representative_user)

    team.refresh_from_db()
    assert team.status == "submitted"


def test_an_unverified_judge_cannot_submit(make_user):
    from apps.accounts.services import EmailNotVerified

    profile = JudgeProfile.objects.create(user=make_user(role=Roles.JUDGE, verified=False))
    JudgeDocument.objects.create(judge=profile, file="judges/cv.pdf")

    with pytest.raises(EmailNotVerified):
        judge_services.submit_application(profile, actor=profile.user)

    profile.refresh_from_db()
    assert profile.status == "draft"


def test_a_verified_judge_can_submit(make_user):
    profile = JudgeProfile.objects.create(user=make_user(role=Roles.JUDGE, verified=True))
    JudgeDocument.objects.create(judge=profile, file="judges/cv.pdf")

    judge_services.submit_application(profile, actor=profile.user)

    profile.refresh_from_db()
    assert profile.status == "submitted"


def test_the_cabinet_sends_an_unverified_person_to_the_page_that_fixes_it(
    client, season, make_user
):
    """The mixin is courtesy; the invariant is the service call above."""
    rep = make_user(verified=False)
    make_team(season, rep)
    client.force_login(rep)

    response = client.post(reverse("teams:submit"))

    assert response.status_code == 302
    assert response.url == reverse("accounts:verify-email-status")


def test_a_judge_poking_at_the_team_submit_url_still_gets_403(client, make_user):
    """Role first, confirmation second — otherwise the wrong role would be
    invited to confirm its address instead of being refused."""
    client.force_login(make_user(role=Roles.JUDGE, verified=False))

    assert client.post(reverse("teams:submit")).status_code == 403


# -- Nothing secret is ever written down ---------------------------------------


def test_neither_the_log_nor_the_audit_trail_holds_the_token(
    client, make_user, django_capture_on_commit_callbacks
):
    """TZ §21. `EmailLog` is readable by every administrator at
    `/management/emails/`, so a stored link would be a stored credential."""
    from apps.accounts.services import send_verification_email

    user = make_user(verified=False)
    with django_capture_on_commit_callbacks(execute=True):
        send_verification_email(user)
    path = link_from_last_email()
    token = path.rstrip("/").rsplit("/", 1)[-1]
    client.get(path)

    log = EmailLog.objects.get(template="emails/verify_email")
    assert log.context == {}
    assert token not in str(log.context)
    for entry in AuditLog.objects.all():
        haystack = f"{entry.before_data}{entry.after_data}{entry.reason}{entry.object_id}"
        assert token not in haystack
        assert TEST_PASSWORD not in haystack


# -- Administrator override ----------------------------------------------------


def test_an_administrator_can_mark_an_address_confirmed(client, make_user):
    """The only way back when the mailbox itself cannot receive the link."""
    target = make_user(verified=False)
    admin = make_user(role=Roles.SUPERADMIN)
    client.force_login(admin)

    response = client.post(
        reverse("accounts_mgmt:verify-email", args=[target.pk]),
        {"reason": "mailbox bounces, identity confirmed by phone"},
    )

    assert response.status_code == 302
    target.refresh_from_db()
    assert target.is_email_verified
    entry = AuditLog.objects.get(action="user.email_verified")
    assert entry.actor == admin
    assert entry.reason.startswith("mailbox bounces")


def test_the_administrator_override_needs_a_reason(client, make_user):
    target = make_user(verified=False)
    client.force_login(make_user(role=Roles.SUPERADMIN))

    client.post(reverse("accounts_mgmt:verify-email", args=[target.pk]), {"reason": ""})

    target.refresh_from_db()
    assert not target.is_email_verified


def test_a_team_representative_cannot_mark_anybody_confirmed(client, make_user):
    target = make_user(verified=False)
    client.force_login(make_user(role=Roles.TEAM))

    response = client.post(
        reverse("accounts_mgmt:verify-email", args=[target.pk]), {"reason": "please"}
    )

    assert response.status_code == 403
    target.refresh_from_db()
    assert not target.is_email_verified


def test_an_administrator_cannot_confirm_their_own_address(client, make_user):
    """`can_manage_account` refuses self-service through the panel."""
    admin = make_user(role=Roles.SUPERADMIN, verified=False)
    client.force_login(admin)

    response = client.post(reverse("accounts_mgmt:verify-email", args=[admin.pk]), {"reason": "me"})

    assert response.status_code == 403
    admin.refresh_from_db()
    assert not admin.is_email_verified

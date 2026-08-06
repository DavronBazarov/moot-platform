"""User notification cabinet + admin EmailLog viewer UI tests (TZ FR-NOT-002,
§23 email nazorati).

Uses the real `config.urls` (ROOT_URLCONF) — no `pytest.mark.urls` override.
`apps.notifications.urls` / `apps.notifications.management_urls` are not yet
wired into `config/urls.py` (integration step, out of this task's file
ownership — see the docstrings in those modules). Until
`path("", include("apps.notifications.urls"))` and
`path("", include("apps.notifications.management_urls"))` are added there,
the `notifications:*` / `notifications_mgmt:*` names won't resolve and these
tests will fail with `NoReverseMatch`; that is expected until the
integration step runs (mirrors apps/appeals/tests/test_management_appeals.py).
"""

from __future__ import annotations

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.notifications.models import EmailLog, EmailStatus, Notification

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"  # noqa: S105 — test fixture, not a real secret


def _make_user(role: str, **overrides) -> User:
    email = overrides.pop("email", f"{role}@example.com")
    return User.objects.create_user(email=email, password=PASSWORD, role=role, **overrides)


# -- User notification cabinet (any authenticated role, FR-NOT-002) ------------------


def test_user_sees_only_own_notifications(client):
    user = _make_user(Roles.TEAM, email="rep@example.com")
    other = _make_user(Roles.TEAM, email="other@example.com")
    Notification.objects.create(user=user, title="Mine", message="hi")
    Notification.objects.create(user=other, title="Not mine", message="hi")
    client.force_login(user)

    response = client.get(reverse("notifications:list"))

    assert response.status_code == 200
    titles = [n.title for n in response.context["notifications"]]
    assert titles == ["Mine"]


def test_unread_notifications_ordered_first(client):
    user = _make_user(Roles.JUDGE)
    Notification.objects.create(user=user, title="Old read", read_at=timezone.now())
    unread = Notification.objects.create(user=user, title="Unread")
    client.force_login(user)

    response = client.get(reverse("notifications:list"))

    notifications = list(response.context["notifications"])
    assert notifications[0].pk == unread.pk


def test_mark_read(client):
    user = _make_user(Roles.TEAM)
    notification = Notification.objects.create(user=user, title="Hi")
    client.force_login(user)

    response = client.post(reverse("notifications:mark-read", args=[notification.pk]), follow=True)

    assert response.status_code == 200
    notification.refresh_from_db()
    assert notification.is_read is True


def test_mark_all_read(client):
    user = _make_user(Roles.TEAM)
    Notification.objects.create(user=user, title="One")
    Notification.objects.create(user=user, title="Two")
    client.force_login(user)

    response = client.post(reverse("notifications:mark-all-read"), follow=True)

    assert response.status_code == 200
    assert Notification.objects.filter(user=user, read_at__isnull=True).count() == 0


def test_mark_read_on_foreign_notification_is_404(client):
    owner = _make_user(Roles.TEAM, email="owner@example.com")
    caller = _make_user(Roles.TEAM, email="caller@example.com")
    notification = Notification.objects.create(user=owner, title="Not yours")
    client.force_login(caller)

    response = client.post(reverse("notifications:mark-read", args=[notification.pk]))

    assert response.status_code == 404
    notification.refresh_from_db()
    assert notification.is_read is False


# -- Admin EmailLog viewer (§23 email nazorati) ---------------------------------------


def test_email_log_list_admin_only(client):
    EmailLog.objects.create(recipient="a@example.com", subject="Hi", body="Body")
    team_user = _make_user(Roles.TEAM)
    client.force_login(team_user)

    response = client.get(reverse("notifications_mgmt:emails_list"))

    assert response.status_code == 403


def test_email_log_list_admin_sees_entries(client):
    EmailLog.objects.create(recipient="a@example.com", subject="Hi there", body="Body")
    admin = _make_user(Roles.ADMIN)
    client.force_login(admin)

    response = client.get(reverse("notifications_mgmt:emails_list"))

    assert response.status_code == 200
    assert "a@example.com" in response.content.decode()


def test_email_log_search_filters_by_recipient_or_subject(client):
    EmailLog.objects.create(recipient="alice@example.com", subject="Welcome", body="")
    EmailLog.objects.create(recipient="bob@example.com", subject="Reminder", body="")
    admin = _make_user(Roles.ADMIN)
    client.force_login(admin)

    response = client.get(reverse("notifications_mgmt:emails_list"), {"q": "alice"})

    recipients = [e.recipient for e in response.context["email_logs"]]
    assert recipients == ["alice@example.com"]


def test_email_log_status_filter(client):
    EmailLog.objects.create(
        recipient="a@example.com", subject="A", body="", status=EmailStatus.SENT
    )
    EmailLog.objects.create(
        recipient="b@example.com", subject="B", body="", status=EmailStatus.FAILED
    )
    admin = _make_user(Roles.ADMIN)
    client.force_login(admin)

    response = client.get(reverse("notifications_mgmt:emails_list"), {"status": "failed"})

    recipients = [e.recipient for e in response.context["email_logs"]]
    assert recipients == ["b@example.com"]


def test_retry_requeues_failed_email_and_flips_to_sent(client):
    email_log = EmailLog.objects.create(
        recipient="retry@example.com",
        subject="Retry me",
        body="Body",
        status=EmailStatus.FAILED,
        attempts=1,
        error="Connection refused",
    )
    admin = _make_user(Roles.ADMIN)
    client.force_login(admin)

    response = client.post(
        reverse("notifications_mgmt:emails_retry", args=[email_log.pk]), follow=True
    )

    assert response.status_code == 200
    email_log.refresh_from_db()
    assert email_log.status == EmailStatus.SENT
    assert email_log.attempts == 2
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["retry@example.com"]


def test_retry_rejects_non_failed_email(client):
    email_log = EmailLog.objects.create(
        recipient="sent@example.com", subject="Already sent", body="", status=EmailStatus.SENT
    )
    admin = _make_user(Roles.ADMIN)
    client.force_login(admin)

    client.post(reverse("notifications_mgmt:emails_retry", args=[email_log.pk]), follow=True)

    email_log.refresh_from_db()
    assert email_log.status == EmailStatus.SENT
    assert email_log.attempts == 0

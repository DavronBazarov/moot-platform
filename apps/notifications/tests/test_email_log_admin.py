"""Admin-facing `EmailLog` viewer UI tests (TZ §12.13, §23 email nazorati).

Answers "is mail actually working" — the summary tiles, filters, search and
the retry action are all exercised here. `apps.notifications.tests.
test_email_channel` already covers the channel itself (`queue_email`,
`deliver`, the Celery task); this file only covers `/management/emails/`.
"""

from __future__ import annotations

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Roles
from apps.audit.models import AuditLog
from apps.common.tests.helpers import next_email
from apps.notifications.models import EmailLog, EmailStatus

pytestmark = pytest.mark.django_db

LIST_URL = "notifications_mgmt:emails-list"


def _make_log(**overrides) -> EmailLog:
    defaults = {
        "recipient": next_email("mail"),
        "subject": "Subject",
        "template": "emails/generic",
        "context": {},
        "language": "en",
        "status": EmailStatus.QUEUED,
    }
    defaults.update(overrides)
    return EmailLog.objects.create(**defaults)


def retry_url(log: EmailLog) -> str:
    return reverse("notifications_mgmt:email-retry", args=[log.pk])


# -- Ruxsat --------------------------------------------------------------


def test_list_redirects_anonymous(client):
    response = client.get(reverse(LIST_URL))

    assert response.status_code == 302
    assert response.url.startswith(reverse("accounts:login"))


@pytest.mark.parametrize("role", [Roles.TEAM, Roles.JUDGE])
def test_list_forbidden_for_non_management_roles(client, make_user, role):
    client.force_login(make_user(role=role))

    response = client.get(reverse(LIST_URL))

    assert response.status_code == 403


def test_list_admin_allowed(client, make_user):
    admin = make_user(role=Roles.ADMIN)
    _make_log(recipient="alice@example.test", subject="Welcome to the Moot")
    client.force_login(admin)

    response = client.get(reverse(LIST_URL))

    assert response.status_code == 200
    content = response.content.decode()
    assert "alice@example.test" in content
    assert "Welcome to the Moot" in content


# -- Filtrlash va qidiruv --------------------------------------------------


def test_status_filter(client, make_user):
    client.force_login(make_user(role=Roles.ADMIN))
    _make_log(status=EmailStatus.SENT, recipient="sent@example.test")
    _make_log(status=EmailStatus.FAILED, recipient="failed@example.test")

    response = client.get(reverse(LIST_URL), {"status": "failed"})

    recipients = [log.recipient for log in response.context["email_logs"]]
    assert recipients == ["failed@example.test"]


def test_template_filter(client, make_user):
    client.force_login(make_user(role=Roles.ADMIN))
    _make_log(template="emails/generic", recipient="a@example.test")
    _make_log(template="emails/judge_assignment", recipient="b@example.test")

    response = client.get(reverse(LIST_URL), {"template": "emails/judge_assignment"})

    recipients = [log.recipient for log in response.context["email_logs"]]
    assert recipients == ["b@example.test"]


def test_search_finds_by_recipient(client, make_user):
    client.force_login(make_user(role=Roles.ADMIN))
    _make_log(recipient="search-target@example.test")
    _make_log(recipient="other@example.test")

    response = client.get(reverse(LIST_URL), {"q": "search-target"})

    recipients = [log.recipient for log in response.context["email_logs"]]
    assert recipients == ["search-target@example.test"]


def test_search_never_matches_context():
    """TZ §21: qidiruv `context` bo'yicha YURMAYDI — u maxfiy bo'lmasa ham."""
    from apps.notifications.management_views import EmailLogListView

    assert EmailLogListView.search_fields == ("recipient", "subject")


# -- Xulosa nishonlari (so'nggi 24 soat) -----------------------------------


def test_summary_tiles_count_last_24_hours(client, make_user):
    client.force_login(make_user(role=Roles.ADMIN))
    _make_log(status=EmailStatus.QUEUED)
    _make_log(status=EmailStatus.SENT)
    _make_log(status=EmailStatus.FAILED)
    _make_log(status=EmailStatus.SENT)
    old = _make_log(status=EmailStatus.FAILED)
    # 24 soatdan eski — nishonda hisoblanmasin.
    EmailLog.objects.filter(pk=old.pk).update(
        created_at=timezone.now() - timezone.timedelta(hours=25)
    )

    response = client.get(reverse(LIST_URL))

    assert response.context["queued_24h"] == 1
    assert response.context["sent_24h"] == 2
    assert response.context["failed_24h"] == 1


# -- Qayta urinish ----------------------------------------------------------


def test_retry_requeues_a_failed_log_and_writes_audit(client, make_user):
    admin = make_user(role=Roles.ADMIN)
    recipient_user = make_user(role=Roles.TEAM)
    log = _make_log(
        status=EmailStatus.FAILED,
        recipient=recipient_user.email,
        user=recipient_user,
        template="emails/generic",
        context={"body": "matn", "url": "/team/"},
        error="SMTPException: relay down",
        attempts=1,
    )
    client.force_login(admin)

    response = client.post(retry_url(log))

    assert response.status_code == 302
    assert response.url == reverse(LIST_URL)
    # Celery `CELERY_TASK_ALWAYS_EAGER` bilan sinov muhitida sinxron ishlaydi
    # — `enqueue()` chaqiruvi shu yerda xatni haqiqatan yetkazadi.
    log.refresh_from_db()
    assert log.status == EmailStatus.SENT
    assert len(mail.outbox) == 1

    entry = AuditLog.objects.get(action="email.retried")
    assert entry.actor == admin
    assert entry.object_id == str(log.pk)
    assert entry.after_data == {"recipient": recipient_user.email, "template": "emails/generic"}


def test_retry_audit_payload_has_no_context(client, make_user):
    """TZ §21 — `context` audit yukiga HECH QACHON tushmaydi."""
    admin = make_user(role=Roles.ADMIN)
    log = _make_log(
        status=EmailStatus.FAILED,
        context={"body": "maxfiy bo'lmagan matn", "url": "/team/"},
    )
    client.force_login(admin)

    client.post(retry_url(log))

    entry = AuditLog.objects.get(action="email.retried")
    assert "context" not in entry.after_data
    assert (entry.before_data or {}).get("context") is None
    assert "maxfiy bo'lmagan matn" not in str(entry.after_data)
    assert "maxfiy bo'lmagan matn" not in str(entry.before_data)


def test_retry_on_a_sent_log_is_refused(client, make_user):
    admin = make_user(role=Roles.ADMIN)
    log = _make_log(status=EmailStatus.SENT)
    client.force_login(admin)

    response = client.post(retry_url(log))

    assert response.status_code == 302
    log.refresh_from_db()
    assert log.status == EmailStatus.SENT
    assert not AuditLog.objects.filter(action="email.retried").exists()
    assert not mail.outbox


def test_retry_on_a_queued_log_is_refused(client, make_user):
    admin = make_user(role=Roles.ADMIN)
    log = _make_log(status=EmailStatus.QUEUED)
    client.force_login(admin)

    response = client.post(retry_url(log))

    assert response.status_code == 302
    log.refresh_from_db()
    assert log.status == EmailStatus.QUEUED
    assert not AuditLog.objects.filter(action="email.retried").exists()


@pytest.mark.parametrize("role", [Roles.TEAM, Roles.JUDGE])
def test_retry_forbidden_for_non_management_roles(client, make_user, role):
    log = _make_log(status=EmailStatus.FAILED)
    client.force_login(make_user(role=role))

    response = client.post(retry_url(log))

    assert response.status_code == 403
    log.refresh_from_db()
    assert log.status == EmailStatus.FAILED

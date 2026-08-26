"""Chiquvchi pochta kanali: `notify_user` → `EmailLog` → `send_email_task`.

Bu yerdagi har bir test bitta invariantni qulflaydi. Ularning aksariyati
"jimgina yo'qolish" turidagi nosozliklarga qarshi: xat ketmaydi, xatolik ham
chiqmaydi, va buni hech kim sezmaydi.
"""

from smtplib import SMTPException

import pytest
from django.core import mail
from django.utils import timezone

from apps.accounts.models import Roles
from apps.notifications.email import GENERIC_TEMPLATE, deliver, queue_email, render_email
from apps.notifications.models import EmailLog, EmailStatus, Notification
from apps.notifications.services import notify_user
from apps.notifications.tasks import purge_email_logs, requeue_stale_emails, send_email_task

pytestmark = pytest.mark.django_db


def test_notify_user_writes_a_notification_and_queues_an_email(make_user):
    """Bitta hodisa — ikkita kanal.

    Ular alohida funksiya bo'lsa, yangi hodisa yozgan odam ertami-kechmi
    birini unutadi va buni hech kim sezmaydi.
    """
    user = make_user()

    notification = notify_user(user, "Ariza tasdiqlandi", "Tabriklaymiz", url="/team/")

    log = EmailLog.objects.get()
    assert Notification.objects.count() == 1
    assert log.recipient == user.email
    assert log.subject == "Ariza tasdiqlandi"
    assert log.template == GENERIC_TEMPLATE
    assert log.notification == notification
    assert log.status == EmailStatus.QUEUED


def test_notify_user_with_email_false_writes_only_a_notification(make_user):
    """Shovqinli hodisalar uchun qochish yo'li — lekin faqat ataylab."""
    user = make_user()

    notify_user(user, "Takroriy eslatma", "…", email=False)

    assert Notification.objects.count() == 1
    assert EmailLog.objects.count() == 0


def test_queue_email_without_an_address_does_not_raise(make_user):
    """Manzilsiz foydalanuvchi jarayonni to'xtatmasligi kerak."""
    user = make_user()
    user.email = ""

    assert queue_email(user, "Sarlavha") is None
    assert EmailLog.objects.count() == 0


def test_context_never_stores_a_secret(make_user):
    """TZ §21: jurnal `/management/emails/` da administratorga ochiq."""
    user = make_user()

    log = queue_email(user, "Sarlavha", context={"body": "matn", "token": "SIR-QIYMAT"})

    assert "token" not in log.context
    assert "SIR-QIYMAT" not in str(log.context)


def test_lazy_text_is_resolved_in_the_recipient_language(make_user):
    """Xabar matnlari `gettext_lazy` bilan yoziladi; lazy proxy JSON'ga sig'maydi.

    Yechish navbatga qo'yish paytida, qabul qiluvchining tilida bo'lishi
    kerak — chaqiruvchi (ko'pincha administrator) qaysi tilda ishlayotgani
    ahamiyatsiz.
    """
    from django.utils.translation import gettext_lazy

    user = make_user(language="ru")

    log = queue_email(user, gettext_lazy("Judge application approved"), context={})

    assert isinstance(log.subject, str)
    assert log.language == "ru"


def test_email_is_rendered_in_the_recipients_language(make_user):
    """Hodisani administrator boshlaydi, lekin xat jamoaning tilida ketadi."""
    user = make_user(language="ru")
    log = queue_email(user, "Sarlavha", context={"body": "matn", "url": "/team/"})

    text, html = render_email(log)

    assert "Sarlavha" in text
    assert "matn" in html


def test_delivered_email_records_its_message_id_and_time(make_user):
    user = make_user()
    log = queue_email(user, "Sarlavha", context={"body": "matn"})

    send_email_task(str(log.pk))

    log.refresh_from_db()
    assert log.status == EmailStatus.SENT
    assert log.sent_at is not None
    assert log.attempts == 1
    assert log.provider_message_id
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [user.email]
    # Matn ham, HTML ham ketadi.
    assert mail.outbox[0].alternatives


def test_a_sent_log_is_not_delivered_twice(make_user):
    """`acks_late` vazifani qayta yetkazishi mumkin."""
    user = make_user()
    log = queue_email(user, "Sarlavha", context={"body": "matn"})
    send_email_task(str(log.pk))

    assert send_email_task(str(log.pk)) == "already-sent"
    assert len(mail.outbox) == 1


def test_a_missing_log_is_not_an_error():
    """Saqlash muddati tozalab yuborgan bo'lishi mumkin."""
    import uuid

    assert send_email_task(str(uuid.uuid4())) == "missing"


def test_smtp_failure_marks_the_log_failed(make_user, monkeypatch):
    """SMTP yotgan bo'lsa biznes amali ALLAQACHON tugagan — xat esa qayta uriniladi."""
    user = make_user()
    log = queue_email(user, "Sarlavha", context={"body": "matn"})

    def explode(_log):
        raise SMTPException("relay down")

    monkeypatch.setattr("apps.notifications.email.deliver", explode)
    monkeypatch.setattr("apps.notifications.tasks.deliver", explode, raising=False)

    with pytest.raises(SMTPException):
        send_email_task(str(log.pk))

    log.refresh_from_db()
    assert log.status == EmailStatus.FAILED
    assert log.attempts == 1
    assert "SMTPException" in log.error
    # Xat matni xato maydoniga sizib chiqmasin (TZ §21).
    assert "matn" not in log.error


def test_requeue_picks_up_a_log_the_broker_never_took(make_user, monkeypatch):
    """Broker yotganda `queue_email` jimgina o'tib ketadi va qator `queued` qoladi."""
    user = make_user()
    log = queue_email(user, "Sarlavha", context={"body": "matn"})
    EmailLog.objects.filter(pk=log.pk).update(
        created_at=timezone.now() - timezone.timedelta(hours=1)
    )

    taken = []
    monkeypatch.setattr("apps.notifications.email.enqueue", lambda pk: taken.append(pk))
    monkeypatch.setattr(
        "apps.notifications.tasks.enqueue", lambda pk: taken.append(pk), raising=False
    )

    assert requeue_stale_emails() == 1
    assert taken == [log.pk]


def test_purge_respects_the_retention_window(make_user, settings):
    settings.EMAIL_LOG_RETENTION_DAYS = 30
    user = make_user()
    old = queue_email(user, "Eski", context={})
    queue_email(user, "Yangi", context={})
    EmailLog.objects.filter(pk=old.pk).update(
        created_at=timezone.now() - timezone.timedelta(days=31)
    )

    assert purge_email_logs() == 1
    assert list(EmailLog.objects.values_list("subject", flat=True)) == ["Yangi"]


def test_judge_email_shows_only_what_the_caller_put_in_it(make_user):
    """Anonimlik invarianti xatda ham amal qiladi (CLAUDE.md, 1-band).

    Xat kabinetdagi matnning nusxasi. Agar shablon O'ZIDAN ma'lumot qo'shsa
    (masalan `{{ log.user.teams.first }}`), anonimlik AYNAN shu yerda
    buziladi va buni hech kim ko'rmaydi: xat na auditda, na kabinetda
    chiqmaydi. Shuning uchun test chaqiruvchi bermagan HAMMA narsaning
    yo'qligini tekshiradi.
    """
    judge = make_user(role=Roles.JUDGE)
    log = queue_email(
        judge,
        "Sizga ish biriktirildi",
        context={"body": "Memorandum IDL-2026-C0001", "url": "/judge/assignments/"},
    )

    text, html = render_email(log)

    for rendered in (text, html):
        # Chaqiruvchi bergan shifr o'z joyida.
        assert "IDL-2026-C0001" in rendered
        # Jamoa/OTM ga olib boradigan hech narsa qo'shilmagan.
        assert "Team" not in rendered
        assert "Institution" not in rendered


def test_queue_is_deferred_until_the_transaction_commits(
    make_user, django_capture_on_commit_callbacks
):
    """`notify_user` ko'pincha `transaction.atomic()` ichida chaqiriladi.

    `on_commit` bo'lmasa worker qator commit bo'lishidan OLDIN uni o'qishga
    urinadi va `DoesNotExist` beradi — tashqi ko'rinishi "xatlar tasodifan
    ketmaydi" bo'lardi.
    """
    user = make_user()

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        notify_user(user, "Sarlavha", "matn")
        # Callback hali ISHLAMAGAN: xat commitdan keyin ketadi.
        assert not mail.outbox

    assert len(callbacks) == 1
    assert len(mail.outbox) == 1


def test_deliver_sets_an_auto_submitted_header(make_user):
    """Otpuskadagi "men yo'qman" avtojavobi qaytib kelmasin."""
    user = make_user()
    log = queue_email(user, "Sarlavha", context={"body": "matn"})

    deliver(log)

    assert mail.outbox[0].extra_headers["Auto-Submitted"] == "auto-generated"

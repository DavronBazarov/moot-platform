"""Yagona bildirishnoma xizmati (TZ FR-NOT-001..003).

Bitta hodisa — IKKITA kanal: kabinet ichidagi `Notification` va xat.
Ikkalasini AYNAN shu funksiya yaratadi. Ular alohida chaqiruv bo'lsa, yangi
hodisa yozgan odam ertami-kechmi birini unutadi va buni hech kim sezmaydi:
xat ketmaydi, xatolik ham chiqmaydi. Bitta funksiya buni imkonsiz qiladi.

Anonimlik invarianti: hakamga yuboriladigan matnda jamoa yoki OTM nomi
BO'LMAYDI — faqat `Team.anonymous_code`. Shuning uchun raund xabarlari
qabul qiluvchining roliga qarab ikki xil matn bilan yoziladi.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable

from django.urls import reverse
from django.utils.formats import date_format
from django.utils.timezone import localtime
from django.utils.translation import gettext as _

from apps.notifications.models import Notification

logger = logging.getLogger(__name__)

# `Notification.type` qiymatlari — kabinetda filtrlash/ikonka uchun.
ACCOUNT = "account"
ROUND_SCHEDULE = "round_schedule"
ROUND_RESULT = "round_result"
CERTIFICATE = "certificate"


def notify_user(
    user,
    subject: str,
    body: str,
    url: str = "",
    notification_type: str = "general",
    *,
    email: bool = True,
    email_template: str | None = None,
) -> Notification | None:
    """Bitta foydalanuvchiga kabinet yozuvi + xat.

    `user` bo'sh bo'lsa (masalan, jamoaning vakili o'chirilgan) yozuv
    yaratilmaydi — chaqiruvchi jarayon esa to'xtamaydi, faqat log qoladi.

    `email=False` — faqat SHOVQINLI hodisalar uchun va har ishlatilishi izoh
    bilan asoslanadi: takrorlanadigan deadline eslatmasi, administratorlarga
    ketadigan yig'ma digest, va pochta ishlamayotgani haqidagi ogohlantirish
    (u xat yuborsa, o'lik relay cheksiz yiqilgan xat yasagan bo'lardi).
    """
    if user is None:
        logger.warning("notify_user called without a recipient: %s", subject)
        return None
    notification = Notification.objects.create(
        user=user,
        type=notification_type,
        title=subject,
        message=body,
        url=url,
    )
    if email:
        from apps.notifications.email import GENERIC_TEMPLATE, queue_email

        queue_email(
            user,
            subject,
            template=email_template or GENERIC_TEMPLATE,
            context={"body": body, "url": url},
            notification=notification,
        )
    return notification


def notify_users(
    users: Iterable,
    subject: str,
    body: str,
    url: str = "",
    notification_type: str = "general",
    *,
    email: bool = True,
    email_template: str | None = None,
) -> list[Notification]:
    """Bir nechta foydalanuvchiga bir xil xabar.

    Bo'sh qiymatlar va takrorlangan foydalanuvchilar tashlab ketiladi — bitta
    odam ikki rolda uchrasa ham (masalan, hakam bir vaqtda tashkilotchi)
    bildirishnoma bir marta yoziladi.
    """
    created: list[Notification] = []
    seen: set = set()
    for user in users:
        if user is None or user.pk in seen:
            continue
        seen.add(user.pk)
        notification = notify_user(
            user,
            subject,
            body,
            url,
            notification_type,
            email=email,
            email_template=email_template,
        )
        if notification is not None:
            created.append(notification)
    return created


def unread_count(user) -> int:
    return Notification.objects.filter(user=user, read_at=None).count()


# -- Raund jadvali (TZ FR-NOT-001) --------------------------------------------
#
# Email davrida bu hodisa hech qanday kanalga ega emas edi va ko'rinmasdi.
# Email yagona kanal bo'lishdan to'xtagach, bu ochiq bo'shliq bo'lib qoldi,
# shuning uchun quyidagi ikki funksiya qo'shildi.


def _when(value) -> str:
    if value is None:
        return _("time to be announced")
    return date_format(localtime(value), "DATETIME_FORMAT")


def _where(venue) -> str:
    if venue is None:
        return _("venue to be announced")
    return str(venue)


def _code(team) -> str:
    """Jamoaning shifri — hakamga faqat shu ko'rsatiladi."""
    return team.anonymous_code or _("code not assigned")


def _team_users(oral_round) -> list:
    return [
        oral_round.claimant_team.representative_user,
        oral_round.respondent_team.representative_user,
    ]


def _judge_users(oral_round) -> list:
    return [
        round_judge.judge.user for round_judge in oral_round.judges.select_related("judge__user")
    ]


def notify_round_scheduled(oral_round, *, updated: bool = False) -> list[Notification]:
    """«Raund jadvali e'lon qilindi yoki o'zgardi» — jamoalar + hakamlar.

    Chaqiruvchi: `apps.oral_rounds.services` — hakamlar biriktirilgandan va
    jadval (vaqt/joy) o'zgartirilgandan keyin. `updated=True` bo'lsa sarlavha
    "o'zgardi" ko'rinishida yoziladi.
    """
    subject = _("Round schedule updated") if updated else _("Round schedule published")
    stage = str(oral_round.stage)
    when = _when(oral_round.starts_at)
    where = _where(oral_round.venue)

    notifications = notify_users(
        _team_users(oral_round),
        subject,
        _(
            "Round %(number)s of %(stage)s: %(when)s, %(where)s. "
            "Claimant %(claimant)s vs respondent %(respondent)s."
        )
        % {
            "number": oral_round.round_number,
            "stage": stage,
            "when": when,
            "where": where,
            "claimant": _code(oral_round.claimant_team),
            "respondent": _code(oral_round.respondent_team),
        },
        url=reverse("teams:dashboard"),
        notification_type=ROUND_SCHEDULE,
    )
    # Hakamga jamoa nomi emas, faqat shifr — anonimlik invarianti.
    notifications += notify_users(
        _judge_users(oral_round),
        subject,
        _(
            "You are assigned to round %(number)s of %(stage)s: %(when)s, %(where)s. "
            "Teams: %(claimant)s vs %(respondent)s."
        )
        % {
            "number": oral_round.round_number,
            "stage": stage,
            "when": when,
            "where": where,
            "claimant": _code(oral_round.claimant_team),
            "respondent": _code(oral_round.respondent_team),
        },
        url=reverse("judges:dashboard"),
        notification_type=ROUND_SCHEDULE,
    )
    return notifications


def notify_round_finalized(oral_round) -> list[Notification]:
    """«Raund yakunlandi» — g'olib tasdiqlangach jamoalar va hakamlarga.

    Chaqiruvchi: `apps.oral_rounds.services.finalize_round`. Matnda ikkala
    tomon ham shifr bilan yoziladi — bir xil matn hakamga ham xavfsiz.
    """
    winner = oral_round.winner_team
    body = _("Round %(number)s of %(stage)s has been finalized. Winner: %(winner)s.") % {
        "number": oral_round.round_number,
        "stage": str(oral_round.stage),
        "winner": _code(winner) if winner is not None else _("not determined"),
    }
    subject = _("Round result confirmed")
    return notify_users(
        _team_users(oral_round), subject, body, reverse("teams:dashboard"), ROUND_RESULT
    ) + notify_users(
        _judge_users(oral_round), subject, body, reverse("judges:dashboard"), ROUND_RESULT
    )


# -- Sertifikat (TZ FR-NOT-001) -----------------------------------------------


def notify_certificate_ready(user, certificate) -> Notification | None:
    """«Sertifikat tayyor» — qabul qiluvchi `User` ga bog'langan bo'lsa.

    Chaqiruvchi: `apps.certificates.services.generate_certificate` muvaffaqiyatli
    tugagach. Sertifikat kimga tegishli ekanini `recipient_reference`
    (TeamMember/JudgeProfile/Coach ID) aniqlaydi; `User` topilmasa (masalan,
    kabinetsiz murabbiy) xabar yozilmaydi va sertifikat faqat panel orqali
    beriladi.
    """
    return notify_user(
        user,
        _("Your certificate is ready"),
        _("Certificate %(serial)s has been issued to you. You can download it as a PDF.")
        % {"serial": certificate.serial_number},
        url=reverse("certificates:download", args=[certificate.verification_code]),
        notification_type=CERTIFICATE,
    )

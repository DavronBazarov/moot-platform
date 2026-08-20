"""Hakam baholash muddati eslatmalari (TZ FR-ASG-004). Beat jadvali F10 da ulanadi."""

from datetime import timedelta

from celery import shared_task
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.notifications.services import notify_user


@shared_task
def remind_written_deadlines() -> dict:
    """Deadline yaqin (24 soat) yoki o'tgan biriktirmalar uchun eslatma yuboradi."""
    from apps.accounts.models import Roles, User
    from apps.written_evaluations.models import AssignmentStatus, WrittenAssignment

    now = timezone.now()
    soon = now + timedelta(hours=24)
    pending = WrittenAssignment.objects.filter(
        status=AssignmentStatus.ASSIGNED, deadline__isnull=False
    ).select_related("judge__user", "memorandum__team")

    reminded, overdue = 0, 0
    overdue_lines = []
    for assignment in pending:
        if assignment.deadline < now:
            overdue += 1
            overdue_lines.append(
                f"- {assignment.judge.user.phone}: "
                f"{assignment.memorandum.team.anonymous_code}/{assignment.memorandum.side}"
            )
            notify_user(
                assignment.judge.user,
                _("Overdue evaluation — International Digital Law Moot"),
                _(
                    "Your written evaluation deadline has passed. Please submit it as soon as "
                    "possible or contact the Organizing Committee."
                ),
            )
        elif assignment.deadline <= soon:
            reminded += 1
            notify_user(
                assignment.judge.user,
                _("Evaluation deadline approaching — International Digital Law Moot"),
                _("Reminder: your written evaluation is due at %(deadline)s.")
                % {"deadline": f"{assignment.deadline:%Y-%m-%d %H:%M %Z}"},
            )

    if overdue_lines:
        admins = User.objects.filter(role__in=[Roles.ADMIN, Roles.SUPERADMIN], is_active=True)
        body = _("Overdue written evaluations:") + "\n" + "\n".join(overdue_lines)
        for admin in admins:
            notify_user(admin, _("Overdue written evaluations — IDL Moot"), body)

    return {"reminded": reminded, "overdue": overdue}

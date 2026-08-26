"""Fabula va izohlar biznes amallari (TZ FR-CLA-001..005)."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.audit.services import log_action
from apps.cases.models import (
    CaseFile,
    ClarificationBatch,
    ClarificationQuestion,
    QuestionStatus,
)
from apps.competitions.models import DeadlineType
from apps.competitions.selectors import get_season_deadline
from apps.notifications.services import notify_user
from apps.teams.models import Team, TeamStatus


def publish_case_file(case_file: CaseFile, actor, request=None) -> CaseFile:
    """Fabula e'lon qilish + barcha tasdiqlangan jamoalarga bildirishnoma (FR-CLA-001)."""
    case_file.published_at = timezone.now()
    case_file.save(update_fields=["published_at", "updated_at"])
    log_action(
        actor=actor,
        action="case.published",
        obj=case_file,
        after={"version": case_file.version, "is_final": case_file.is_final},
        request=request,
    )
    _notify_approved_teams(
        case_file.season,
        _("Case published") + " — International Digital Law Moot",
        _(
            'The case file "%(title)s" (v%(version)s) has been published. '
            "Log in to your team cabinet to download it."
        )
        % {"title": case_file.title, "version": case_file.version},
    )
    return case_file


def submit_question(team: Team, question_text: str, request=None) -> ClarificationQuestion:
    """FR-CLA-002: faqat tasdiqlangan jamoa, muddat ichida."""
    from apps.competitions.services import ensure_not_archived

    ensure_not_archived(team.season)
    if team.status != TeamStatus.APPROVED:
        raise ValidationError(_("Only approved teams may submit clarification questions."))
    deadline = get_season_deadline(team.season, DeadlineType.CLARIFICATION_QUESTIONS)
    if deadline and deadline.ends_at < timezone.now():
        raise ValidationError(_("The clarification question deadline has passed."))
    if not question_text.strip():
        raise ValidationError(_("Question text is required."))
    question = ClarificationQuestion.objects.create(
        season=team.season, team=team, question=question_text.strip()
    )
    log_action(
        actor=team.representative_user,
        action="clarification.question_submitted",
        obj=question,
        request=request,
    )
    return question


QUESTION_TRANSITIONS: dict[str, set[str]] = {
    QuestionStatus.SUBMITTED: {QuestionStatus.UNDER_REVIEW, QuestionStatus.REJECTED},
    QuestionStatus.UNDER_REVIEW: {
        QuestionStatus.ACCEPTED,
        QuestionStatus.REJECTED,
    },
    QuestionStatus.ACCEPTED: {QuestionStatus.INCLUDED},
}


def allowed_question_statuses(status: str) -> list[tuple[str, str]]:
    """Shu holatdan o'tish mumkin bo'lgan holatlar, `choices` tartibida.

    Qaror baribir `set_question_status` da tekshiriladi — bu funksiya faqat
    administratorga imkonsiz variantni ko'rsatmaslik uchun
    (`apps.appeals.management_views` dagi `allowed_transitions` kabi).
    """
    allowed = QUESTION_TRANSITIONS.get(status, set())
    return [(value, label) for value, label in QuestionStatus.choices if value in allowed]


def set_question_status(
    question: ClarificationQuestion, new_status: str, actor, note: str = "", request=None
) -> ClarificationQuestion:
    allowed = QUESTION_TRANSITIONS.get(question.status, set())
    if new_status not in allowed:
        raise ValidationError(
            _("%(from_status)s → %(to_status)s is not allowed")
            % {"from_status": question.status, "to_status": new_status}
        )
    before = question.status
    question.status = new_status
    if note:
        question.admin_note = note
    question.save(update_fields=["status", "admin_note", "updated_at"])
    log_action(
        actor=actor,
        action="clarification.question_status_changed",
        obj=question,
        before={"status": before},
        after={"status": new_status},
        reason=note,
        request=request,
    )
    return question


def publish_batch(batch: ClarificationBatch, actor, request=None) -> ClarificationBatch:
    """FR-CLA-004: to'plamni BIR VAQTDA e'lon qilish — atomik, keyin ommaviy bildirishnoma."""
    if batch.status == ClarificationBatch.Status.PUBLISHED:
        raise ValidationError(_("This batch is already published."))
    if not batch.clarifications.exists() and not batch.file:
        raise ValidationError(_("Cannot publish an empty batch (no clarifications, no file)."))
    now = timezone.now()
    with transaction.atomic():
        batch.status = ClarificationBatch.Status.PUBLISHED
        batch.published_at = now
        batch.published_by = actor
        batch.save(update_fields=["status", "published_at", "published_by", "updated_at"])
        batch.clarifications.update(published_at=now)
        included_question_ids = batch.clarifications.exclude(question=None).values_list(
            "question_id", flat=True
        )
        ClarificationQuestion.objects.filter(pk__in=included_question_ids).update(
            status=QuestionStatus.INCLUDED
        )
        log_action(
            actor=actor,
            action="clarification.batch_published",
            obj=batch,
            after={"published_at": now.isoformat(), "count": batch.clarifications.count()},
            request=request,
        )
    _notify_approved_teams(
        batch.season,
        _("Official clarifications published") + " — International Digital Law Moot",
        _(
            'Official clarifications "%(title)s" have been published. '
            "All teams receive this notification at the same time."
        )
        % {"title": batch.title},
    )
    return batch


def _notify_approved_teams(season, subject: str, body: str) -> int:
    teams = Team.objects.filter(season=season, status=TeamStatus.APPROVED).select_related(
        "representative_user"
    )
    count = 0
    for team in teams:
        notify_user(team.representative_user, subject, body)
        count += 1
    return count

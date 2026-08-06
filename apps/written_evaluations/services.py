"""Hakam taqsimoti va yozma baholash hisoblari (TZ FR-ASG, FR-WEV)."""

import secrets
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.audit.services import log_action
from apps.competitions.models import DeadlineType
from apps.competitions.selectors import get_season_deadline
from apps.judges.models import JudgeProfile, JudgeStatus
from apps.judges.services import has_conflict_with_team
from apps.memorandums.models import AnonymityStatus, Memorandum, MemorandumStatus
from apps.notifications.services import notify_user
from apps.written_evaluations.models import (
    CRITERIA_MAX,
    AssignmentStatus,
    WrittenAssignment,
    WrittenEvaluation,
)

JUDGES_PER_MEMORANDUM = 2  # TZ FR-ASG-001


def _active_assignment_counts(season) -> dict:
    """Hakamning mavsumdagi yuklamasi.

    Bajarilgan ish ham yuklamaga kiradi: `max_written_assignments` — mavsum
    bo'yicha chegara, joriy ochiq ishlar soni emas. Faqat REASSIGNED yozuvlar
    hisobga olinmaydi — u biriktirma boshqa hakamga o'tkazilgan.
    """
    rows = (
        WrittenAssignment.objects.filter(memorandum__season=season)
        .exclude(status=AssignmentStatus.REASSIGNED)
        .values("judge_id")
        .annotate(n=Count("id"))
    )
    return {r["judge_id"]: r["n"] for r in rows}


def assign_judges(season, actor, request=None) -> dict:
    """TZ FR-ASG-002: avtomatik taqsimlash.

    Hisobga oladi: faqat approved hakamlar, yuklama limiti, conflict,
    takroriy biriktirmaslik, imkon qadar teng taqsimot.
    """
    judges = list(JudgeProfile.objects.filter(status=JudgeStatus.APPROVED).select_related("user"))
    if len(judges) < JUDGES_PER_MEMORANDUM:
        raise ValidationError(_("Not enough approved judges to assign."))

    counts = _active_assignment_counts(season)
    deadline = get_season_deadline(season, DeadlineType.WRITTEN_EVALUATION)
    deadline_at = deadline.ends_at if deadline else None

    # XAVFSIZLIK (TZ §18.3): anonimlik tekshiruvidan o'tmagan (FLAGGED/PENDING)
    # memorandumlar taqsimlanmaydi — avval admin ko'rib chiqadi.
    blocked = list(
        Memorandum.objects.filter(season=season, status=MemorandumStatus.SUBMITTED)
        .exclude(active_version=None)
        .exclude(anonymity_status=AnonymityStatus.PASSED)
        .values_list("team__anonymous_code", "side", "anonymity_status")
    )

    memoranda = (
        Memorandum.objects.filter(
            season=season,
            status=MemorandumStatus.SUBMITTED,
            anonymity_status=AnonymityStatus.PASSED,
        )
        .exclude(active_version=None)
        .select_related("team__institution")
        .annotate(
            # Topshirilgan baho ham "band" o'rin: aks holda baholar tugagach
            # memorandum yana bo'sh ko'rinib, qayta taqsimlanardi.
            active_assignments=Count(
                "assignments", filter=~Q(assignments__status=AssignmentStatus.REASSIGNED)
            )
        )
    )

    assigned = 0
    skipped = [
        _("%(code)s/%(side)s: anonymity check not passed (%(status)s) — review before assigning")
        % {"code": code, "side": side, "status": status}
        for code, side, status in blocked
    ]
    for memorandum in memoranda:
        needed = JUDGES_PER_MEMORANDUM - memorandum.active_assignments
        if needed <= 0:
            continue
        # `uniq_assignment_memorandum_judge` (memorandum, judge) bo'yicha yagona —
        # shuning uchun HAR QANDAY holatdagi yozuv hisobga olinadi, REASSIGNED ham.
        existing_judges = set(memorandum.assignments.values_list("judge_id", flat=True))
        # teng taqsimot: eng kam yuklamali hakamlar birinchi; tenglikda tasodifiy
        candidates = sorted(judges, key=lambda j: (counts.get(j.pk, 0), secrets.randbelow(1000)))
        picked = []
        for judge in candidates:
            if len(picked) == needed:
                break
            if judge.pk in existing_judges:
                continue
            if counts.get(judge.pk, 0) >= judge.max_written_assignments:
                continue
            if has_conflict_with_team(judge, memorandum.team):
                continue
            picked.append(judge)

        if len(picked) < needed:
            skipped.append(
                _("%(code)s/%(side)s: only %(count)s eligible judges")
                % {
                    "code": memorandum.team.anonymous_code,
                    "side": memorandum.side,
                    "count": len(picked),
                }
            )
            continue

        with transaction.atomic():
            for judge in picked:
                assignment = WrittenAssignment.objects.create(
                    memorandum=memorandum,
                    judge=judge,
                    deadline=deadline_at,
                    assigned_by=actor,
                )
                counts[judge.pk] = counts.get(judge.pk, 0) + 1
                assigned += 1
                log_action(
                    actor=actor,
                    action="assignment.created",
                    obj=assignment,
                    after={
                        "memorandum": str(memorandum.pk),
                        "judge": judge.user.email,
                    },
                    request=request,
                )
                notify_user(
                    judge.user,
                    _("New written evaluation assigned — International Digital Law Moot"),
                    _(
                        "You have been assigned a memorandum for written evaluation. "
                        "Log in to your judge cabinet to begin."
                    )
                    + (
                        _(" Deadline: %(deadline)s.")
                        % {"deadline": f"{deadline_at:%Y-%m-%d %H:%M %Z}"}
                        if deadline_at
                        else ""
                    ),
                )
    return {"assigned": assigned, "skipped": skipped}


def reassign(
    assignment: WrittenAssignment, new_judge: JudgeProfile, actor, reason: str, request=None
) -> WrittenAssignment:
    """TZ FR-ASG-003: qo'lda qayta biriktirish — eski yozuv saqlanadi, audit bilan."""
    if not reason.strip():
        raise ValidationError(_("Reason is required for reassignment."))
    if new_judge.status != JudgeStatus.APPROVED:
        raise ValidationError(_("New judge must be approved."))
    if new_judge.pk == assignment.judge_id:
        raise ValidationError(_("Assignment already belongs to this judge."))
    if has_conflict_with_team(new_judge, assignment.memorandum.team):
        raise ValidationError(_("New judge has a declared conflict with this team."))
    if WrittenAssignment.objects.filter(
        memorandum=assignment.memorandum,
        judge=new_judge,
        status=AssignmentStatus.ASSIGNED,
    ).exists():
        raise ValidationError(_("This judge is already assigned to this memorandum."))

    with transaction.atomic():
        assignment.status = AssignmentStatus.REASSIGNED
        assignment.save(update_fields=["status", "updated_at"])
        new_assignment = WrittenAssignment.objects.create(
            memorandum=assignment.memorandum,
            judge=new_judge,
            deadline=assignment.deadline,
            assigned_by=actor,
            reassigned_from=assignment,
        )
        log_action(
            actor=actor,
            action="assignment.reassigned",
            obj=new_assignment,
            before={"judge": assignment.judge.user.email},
            after={"judge": new_judge.user.email},
            reason=reason,
            request=request,
        )
    notify_user(
        new_judge.user,
        _("New written evaluation assigned — International Digital Law Moot"),
        _("You have been assigned a memorandum for written evaluation (reassignment)."),
    )
    return new_assignment


# -- Baholash (FR-WEV) ---------------------------------------------------------


def _validate_scores(scores: dict, season) -> Decimal:
    step = season.scoring_config.decimal_step
    total = Decimal("0")
    for field, max_value in CRITERIA_MAX.items():
        value = scores.get(field)
        if value is None:
            raise ValidationError(_("Score required: %(field)s") % {"field": field})
        value = Decimal(str(value))
        if value < 0 or value > max_value:
            raise ValidationError(
                _("%(field)s must be between 0 and %(max)s.") % {"field": field, "max": max_value}
            )
        if step and (value % step) != 0:
            raise ValidationError(
                _("%(field)s must be in steps of %(step)s.") % {"field": field, "step": step}
            )
        total += value
    return total


def save_evaluation(
    assignment: WrittenAssignment,
    scores: dict,
    comments: str,
    actor,
    submit: bool = False,
    anonymity_violation: bool = False,
    request=None,
) -> WrittenEvaluation:
    """FR-WEV-003,004: draft saqlash yoki yakuniy topshirish."""
    if assignment.status == AssignmentStatus.REASSIGNED:
        raise ValidationError(_("This assignment is not active."))
    evaluation, __ = WrittenEvaluation.objects.get_or_create(assignment=assignment)
    if evaluation.is_submitted:
        raise ValidationError(_("Submitted evaluation cannot be changed (FR-WEV-004)."))

    season = assignment.memorandum.season
    now = timezone.now()
    if submit:
        total = _validate_scores(scores, season)
        evaluation.total_score = total
        evaluation.submitted_at = now
        assignment.status = AssignmentStatus.COMPLETED
        assignment.save(update_fields=["status", "updated_at"])
    else:
        # draftda qisman ballarga ruxsat; kiritilganlari validatsiya qilinadi
        partial = {k: v for k, v in scores.items() if v is not None}
        for field, value in partial.items():
            value = Decimal(str(value))
            if value < 0 or value > CRITERIA_MAX[field]:
                raise ValidationError(
                    _("%(field)s must be between 0 and %(max)s.")
                    % {"field": field, "max": CRITERIA_MAX[field]}
                )
        evaluation.draft_saved_at = now

    for field in CRITERIA_MAX:
        if scores.get(field) is not None:
            setattr(evaluation, field, Decimal(str(scores[field])))
    evaluation.comments = comments
    evaluation.anonymity_violation_flag = anonymity_violation
    evaluation.save()

    log_action(
        actor=actor,
        action="evaluation.submitted" if submit else "evaluation.draft_saved",
        obj=evaluation,
        after={"total": str(evaluation.total_score) if submit else None},
        request=request,
    )
    if anonymity_violation:
        log_action(
            actor=actor,
            action="evaluation.anonymity_violation_flagged",
            obj=assignment.memorandum,
            request=request,
        )
    return evaluation


def reopen_evaluation(
    evaluation: WrittenEvaluation, actor, reason: str, request=None
) -> WrittenEvaluation:
    """FR-WEV-004: faqat admin sabab bilan qayta ochadi."""
    if not reason.strip():
        raise ValidationError(_("Reason is required to reopen an evaluation."))
    if not evaluation.is_submitted:
        raise ValidationError(_("Evaluation is not submitted."))
    evaluation.reopened_at = timezone.now()
    evaluation.reopened_by = actor
    evaluation.reopen_reason = reason
    evaluation.submitted_at = None
    evaluation.save(
        update_fields=["reopened_at", "reopened_by", "reopen_reason", "submitted_at", "updated_at"]
    )
    assignment = evaluation.assignment
    assignment.status = AssignmentStatus.ASSIGNED
    assignment.save(update_fields=["status", "updated_at"])
    log_action(
        actor=actor,
        action="evaluation.reopened",
        obj=evaluation,
        reason=reason,
        request=request,
    )
    notify_user(
        assignment.judge.user,
        _("Evaluation reopened — International Digital Law Moot"),
        _("Your written evaluation has been reopened by the Organizing Committee: %(reason)s")
        % {"reason": reason},
    )
    return evaluation


def memorandum_written_score(memorandum: Memorandum) -> dict:
    """FR-WEV-005,006: ikki hakam o'rtachasi va jarimadan keyingi yakuniy ball."""
    totals = list(
        WrittenEvaluation.objects.filter(
            assignment__memorandum=memorandum,
            submitted_at__isnull=False,
        ).values_list("total_score", flat=True)
    )
    if len(totals) < JUDGES_PER_MEMORANDUM:
        return {"complete": False, "average": None, "final": None, "count": len(totals)}
    average = sum(totals) / len(totals)
    final = max(Decimal("0"), average - memorandum.penalty_points)
    return {"complete": True, "average": average, "final": final, "count": len(totals)}

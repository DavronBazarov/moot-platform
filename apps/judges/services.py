"""Hakam arizasi holat mashinasi va deklaratsiyalar (TZ FR-JUD-001..004)."""

from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.text import format_lazy
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from apps.accounts.services import require_verified_email
from apps.audit.services import log_action
from apps.judges.models import ConflictDeclaration, JudgeProfile, JudgeStatus
from apps.notifications.services import notify_user

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    JudgeStatus.DRAFT: {JudgeStatus.SUBMITTED},
    JudgeStatus.SUBMITTED: {JudgeStatus.UNDER_REVIEW},
    JudgeStatus.UNDER_REVIEW: {JudgeStatus.APPROVED, JudgeStatus.REJECTED},
    JudgeStatus.APPROVED: {JudgeStatus.SUSPENDED},
    JudgeStatus.SUSPENDED: {JudgeStatus.APPROVED},
}

STATUS_NOTIFICATIONS = {
    JudgeStatus.SUBMITTED: (
        format_lazy(
            "{} — International Digital Law Moot", gettext_lazy("Judge application received")
        ),
        gettext_lazy(
            "Your judge application has been received and will be reviewed by the Organizing "
            "Committee."
        ),
    ),
    JudgeStatus.APPROVED: (
        format_lazy(
            "{} — International Digital Law Moot", gettext_lazy("Judge application approved")
        ),
        gettext_lazy("Congratulations! Your judge application has been approved."),
    ),
    JudgeStatus.REJECTED: (
        format_lazy(
            "{} — International Digital Law Moot", gettext_lazy("Judge application decision")
        ),
        gettext_lazy("We are sorry to inform you that your judge application was not approved."),
    ),
    JudgeStatus.SUSPENDED: (
        format_lazy("{} — International Digital Law Moot", gettext_lazy("Judge status update")),
        gettext_lazy(
            "Your judge status has been temporarily suspended. The Organizing Committee will "
            "contact you."
        ),
    ),
}


class InvalidTransition(Exception):
    pass


def _transition(profile: JudgeProfile, new_status: str, actor, reason: str = "", request=None):
    allowed = ALLOWED_TRANSITIONS.get(profile.status, set())
    if new_status not in allowed:
        raise InvalidTransition(
            _("%(from_status)s → %(to_status)s is not allowed")
            % {"from_status": profile.status, "to_status": new_status}
        )
    before = profile.status
    profile.status = new_status
    profile.save(update_fields=["status", "updated_at"])
    log_action(
        actor=actor,
        action="judge.status_changed",
        obj=profile,
        before={"status": before},
        after={"status": new_status},
        reason=reason,
        request=request,
    )
    notification = STATUS_NOTIFICATIONS.get(new_status)
    if notification:
        notify_user(profile.user, notification[0], notification[1])
    return profile


def submit_application(profile: JudgeProfile, actor, request=None) -> JudgeProfile:
    if profile.status not in (JudgeStatus.DRAFT,):
        raise InvalidTransition(
            _("Cannot submit from status %(status)s") % {"status": profile.status}
        )
    # FR-AUTH-002 — `apps.teams.services.submit_team` dagi kabi: biriktirish,
    # jadval va baholash muddati haqidagi xabarlar aynan shu manzilga ketadi.
    require_verified_email(profile.user)
    if not profile.documents.exists():
        raise ValidationError(_("At least one supporting document is required."))
    profile.submitted_at = timezone.now()
    profile.save(update_fields=["submitted_at", "updated_at"])
    return _transition(profile, JudgeStatus.SUBMITTED, actor, request=request)


def start_review(profile: JudgeProfile, actor, request=None) -> JudgeProfile:
    return _transition(profile, JudgeStatus.UNDER_REVIEW, actor, request=request)


def approve_judge(profile: JudgeProfile, actor, request=None) -> JudgeProfile:
    profile.approved_at = timezone.now()
    profile.approved_by = actor
    profile.save(update_fields=["approved_at", "approved_by", "updated_at"])
    return _transition(profile, JudgeStatus.APPROVED, actor, request=request)


def reject_judge(profile: JudgeProfile, actor, reason: str, request=None) -> JudgeProfile:
    profile.rejection_reason = reason
    profile.save(update_fields=["rejection_reason", "updated_at"])
    return _transition(profile, JudgeStatus.REJECTED, actor, reason=reason, request=request)


def suspend_judge(profile: JudgeProfile, actor, reason: str, request=None) -> JudgeProfile:
    return _transition(profile, JudgeStatus.SUSPENDED, actor, reason=reason, request=request)


def reinstate_judge(profile: JudgeProfile, actor, reason: str = "", request=None) -> JudgeProfile:
    return _transition(profile, JudgeStatus.APPROVED, actor, reason=reason, request=request)


def set_workload(
    profile: JudgeProfile, actor, max_written: int, max_oral: int, request=None
) -> JudgeProfile:
    """FR-JUD-003: yuklama limitlari — audit bilan."""
    before = {
        "max_written_assignments": profile.max_written_assignments,
        "max_oral_rounds": profile.max_oral_rounds,
    }
    profile.max_written_assignments = max_written
    profile.max_oral_rounds = max_oral
    profile.save(update_fields=["max_written_assignments", "max_oral_rounds", "updated_at"])
    log_action(
        actor=actor,
        action="judge.workload_changed",
        obj=profile,
        before=before,
        after={"max_written_assignments": max_written, "max_oral_rounds": max_oral},
        request=request,
    )
    return profile


def confirm_declaration(declaration: ConflictDeclaration, actor, request=None):
    """FR-JUD-004: deklaratsiyani raqamli tasdiqlash."""
    declaration.confirmed_at = timezone.now()
    declaration.save(update_fields=["confirmed_at", "updated_at"])
    log_action(
        actor=actor,
        action="judge.conflict_declared",
        obj=declaration,
        after={
            "has_conflict": declaration.has_conflict,
            "type": declaration.declaration_type,
        },
        request=request,
    )
    return declaration


def has_conflict_with_team(judge: JudgeProfile, team) -> bool:
    """Taqsimlash algoritmi uchun (F7): hakam-jamoa conflict tekshiruvi."""
    return (
        ConflictDeclaration.objects.filter(
            judge=judge,
            season=team.season,
            has_conflict=True,
        )
        .filter(models_q_team_or_institution(team))
        .exists()
    )


def models_q_team_or_institution(team):
    from django.db.models import Q

    q = Q(team=team)
    if team.institution_id:
        q |= Q(institution_id=team.institution_id)
    return q

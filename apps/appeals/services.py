"""E'tirozlar va jarimalar (TZ FR-APL-001..005)."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.appeals.models import Appeal, AppealStatus, Penalty, PenaltyType
from apps.audit.services import log_action
from apps.notifications.services import notify_user
from apps.teams.models import Team, TeamStatus

APPEAL_TRANSITIONS: dict[str, set[str]] = {
    AppealStatus.SUBMITTED: {AppealStatus.UNDER_REVIEW, AppealStatus.REJECTED},
    AppealStatus.UNDER_REVIEW: {
        AppealStatus.INFO_REQUESTED,
        AppealStatus.SATISFIED,
        AppealStatus.REJECTED,
    },
    AppealStatus.INFO_REQUESTED: {AppealStatus.UNDER_REVIEW},
    AppealStatus.SATISFIED: {AppealStatus.CLOSED},
    AppealStatus.REJECTED: {AppealStatus.CLOSED},
}


def submit_appeal(
    team: Team,
    description: str,
    requested_action: str = "",
    related_team: Team | None = None,
    related_round=None,
    request=None,
) -> Appeal:
    """FR-APL-001: faqat tasdiqlangan jamoa; hakam bahosiga e'tiroz emas (UI ogohlantiradi)."""
    from apps.competitions.services import ensure_not_archived

    ensure_not_archived(team.season)
    if team.status != TeamStatus.APPROVED:
        raise ValidationError(_("Only approved teams may submit appeals."))
    if not description.strip():
        raise ValidationError(_("Description is required."))
    appeal = Appeal.objects.create(
        season=team.season,
        team=team,
        description=description.strip(),
        requested_action=requested_action.strip(),
        related_team=related_team,
        related_round=related_round,
    )
    log_action(
        actor=team.representative_user,
        action="appeal.submitted",
        obj=appeal,
        request=request,
    )
    return appeal


def set_appeal_status(
    appeal: Appeal, new_status: str, actor, decision: str = "", request=None
) -> Appeal:
    """FR-APL-003,004: holat mashinasi; qaror matni bilan."""
    allowed = APPEAL_TRANSITIONS.get(appeal.status, set())
    if new_status not in allowed:
        raise ValidationError(
            _("%(from_status)s → %(to_status)s is not allowed")
            % {"from_status": appeal.status, "to_status": new_status}
        )
    before = appeal.status
    appeal.status = new_status
    if new_status in (AppealStatus.SATISFIED, AppealStatus.REJECTED):
        if not decision.strip():
            raise ValidationError(_("Decision text is required."))
        appeal.decision = decision
        appeal.decided_by = actor
        appeal.decided_at = timezone.now()
    appeal.save()
    log_action(
        actor=actor,
        action="appeal.status_changed",
        obj=appeal,
        before={"status": before},
        after={"status": new_status},
        reason=decision,
        request=request,
    )
    if new_status in (AppealStatus.SATISFIED, AppealStatus.REJECTED, AppealStatus.INFO_REQUESTED):
        subject = {
            AppealStatus.SATISFIED: _("Appeal decision: satisfied"),
            AppealStatus.REJECTED: _("Appeal decision: rejected"),
            AppealStatus.INFO_REQUESTED: _("Appeal: additional information requested"),
        }[new_status]
        notify_user(
            appeal.team.representative_user,
            f"{subject} — International Digital Law Moot",
            decision or _("Please check your team cabinet for details."),
        )
    return appeal


def apply_penalty(
    *,
    team: Team,
    points,
    reason: str,
    actor,
    penalty_type: str = PenaltyType.OTHER,
    memorandum=None,
    oral_round=None,
    appeal=None,
    request=None,
) -> Penalty:
    """FR-APL-004: qaror bilan jarima qo'llash — audit majburiy."""
    if not reason.strip():
        raise ValidationError(_("Reason is required for a penalty."))
    points = Decimal(str(points))
    if points <= 0:
        raise ValidationError(_("Penalty points must be positive."))
    penalty = Penalty.objects.create(
        season=team.season,
        team=team,
        type=penalty_type,
        points=points,
        reason=reason,
        applied_by=actor,
        memorandum=memorandum,
        oral_round=oral_round,
        appeal=appeal,
    )
    log_action(
        actor=actor,
        action="penalty.applied",
        obj=penalty,
        after={"points": str(points), "team": team.anonymous_code},
        reason=reason,
        request=request,
    )
    notify_user(
        team.representative_user,
        _("Penalty applied — International Digital Law Moot"),
        _("A penalty of %(points)s points has been applied to your team: %(reason)s")
        % {"points": points, "reason": reason},
    )
    return penalty


def deactivate_penalty(penalty: Penalty, actor, reason: str, request=None) -> Penalty:
    if not reason.strip():
        raise ValidationError(_("Reason is required."))
    penalty.is_active = False
    penalty.save(update_fields=["is_active", "updated_at"])
    log_action(
        actor=actor, action="penalty.deactivated", obj=penalty, reason=reason, request=request
    )
    return penalty

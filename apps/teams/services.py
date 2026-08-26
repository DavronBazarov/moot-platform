"""Jamoa arizasi biznes amallari: holat mashinasi, shifr, validatsiya.

TZ FR-TEAM-001..010. Barcha muhim o'tishlar audit logga yoziladi.
"""

import secrets
import string

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.accounts.services import require_verified_email
from apps.audit.services import log_action
from apps.common.email import normalize_email
from apps.notifications.services import notify_user
from apps.teams.models import Team, TeamStatus

MIN_MEMBERS = 2
MAX_MEMBERS = 4

# Ruxsat etilgan holat o'tishlari (FR-TEAM-007, §11.1)
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    TeamStatus.DRAFT: {TeamStatus.SUBMITTED},
    TeamStatus.SUBMITTED: {TeamStatus.UNDER_REVIEW},
    TeamStatus.UNDER_REVIEW: {
        TeamStatus.NEEDS_CORRECTION,
        TeamStatus.APPROVED,
        TeamStatus.REJECTED,
    },
    TeamStatus.NEEDS_CORRECTION: {TeamStatus.SUBMITTED},
    TeamStatus.APPROVED: {TeamStatus.WITHDRAWN, TeamStatus.DISQUALIFIED},
}


class InvalidTransition(Exception):
    pass


def _transition(team: Team, new_status: str, actor, reason: str = "", request=None) -> Team:
    allowed = ALLOWED_TRANSITIONS.get(team.status, set())
    if new_status not in allowed:
        raise InvalidTransition(
            _("%(before)s → %(after)s is not allowed")
            % {"before": team.status, "after": new_status}
        )
    before = team.status
    team.status = new_status
    team.save(update_fields=["status", "updated_at"])
    log_action(
        actor=actor,
        action="team.status_changed",
        obj=team,
        before={"status": before},
        after={"status": new_status},
        reason=reason,
        request=request,
    )
    return team


def validate_team_composition(team: Team) -> None:
    """FR-TEAM-002: 2–4 talaba. Murabbiy OneToOne bilan cheklangan (FR-TEAM-003)."""
    count = team.members.filter(is_active=True).count()
    if count < MIN_MEMBERS:
        raise ValidationError(
            _("Team must have at least %(min)s members (has %(count)s).")
            % {"min": MIN_MEMBERS, "count": count}
        )
    if count > MAX_MEMBERS:
        raise ValidationError(
            _("Team must have at most %(max)s members (has %(count)s).")
            % {"max": MAX_MEMBERS, "count": count}
        )


def validate_student_uniqueness(team: Team) -> None:
    """FR-TEAM-005: bir talaba bir mavsumda faqat bitta jamoada (EMAIL bo'yicha).

    Talabaning shaxsini email manzili aniqlaydi. `TeamMember.email` da
    `User.email` dagi kabi DB cheklovi YO'Q (u login identifikatori emas),
    shuning uchun solishtirish `Lower()` bilan ketadi: seed yoki django-admin
    orqali aralash registrda yozilgan qator ham topiladi va bir odam ikki
    jamoaga `Ivan@x.uz` / `ivan@x.uz` bo'lib yozila olmaydi.

    Gmail nuqta/plus alias'lari ATAYLAB hisobga olinmaydi: universitet
    domenida `a.b@` va `ab@` — ikki xil odam, ularni birlashtirish begona
    talabani jimgina rad etardi.
    """
    from apps.teams.models import TeamMember

    emails = []
    for member in team.members.filter(is_active=True):
        try:
            emails.append(normalize_email(member.email))
        except ValidationError:
            raise ValidationError(
                _("Member %(name)s has an invalid email address.")
                % {"name": f"{member.last_name} {member.first_name}".strip()}
            ) from None
    if len(set(emails)) != len(emails):
        raise ValidationError(_("Duplicate member email addresses inside the team."))

    clash = (
        TeamMember.objects.annotate(email_key=Lower("email"))
        .filter(
            team__season=team.season,
            is_active=True,
            email_key__in=emails,
        )
        .exclude(team=team)
        .exclude(team__status__in=[TeamStatus.REJECTED, TeamStatus.WITHDRAWN])
        .first()
    )
    if clash:
        raise ValidationError(
            _("Student %(email)s is already registered in another team this season.")
            % {"email": clash.email}
        )


def validate_university_limit(team: Team) -> None:
    """FR-TEAM-006: standartda bir OTMdan bitta jamoa (mavsum sozlamasidan)."""
    if team.institution_id is None:
        return
    limit = int(team.season.settings.get("max_teams_per_university", 1))
    existing = (
        Team.objects.filter(season=team.season, institution=team.institution)
        .exclude(pk=team.pk)
        .exclude(status__in=[TeamStatus.REJECTED, TeamStatus.WITHDRAWN])
        .count()
    )
    if existing >= limit:
        raise ValidationError(
            _("This university has already reached its team limit for the season.")
        )


def submit_team(team: Team, actor, request=None) -> Team:
    """Draft/NeedsCorrection → Submitted, to'liq validatsiya bilan."""
    from apps.competitions.services import ensure_not_archived

    ensure_not_archived(team.season)
    if team.status not in (TeamStatus.DRAFT, TeamStatus.NEEDS_CORRECTION):
        raise InvalidTransition(_("Cannot submit from status %(status)s") % {"status": team.status})
    # FR-AUTH-002. Tekshiruv AYNAN shu yerda, view'da emas: butun tanlov
    # davomida tashkilotchi vakil bilan faqat shu manzil orqali bog'lanadi
    # (tuzatishga qaytarish, natijalar, raund jadvali), ya'ni tasdiqlanmagan
    # manzil bilan qabul qilingan ariza — yetib bormaydigan yozishmalar.
    require_verified_email(team.representative_user)
    validate_team_composition(team)
    validate_student_uniqueness(team)
    validate_university_limit(team)
    if not team.consent_confirmed:
        raise ValidationError(_("Consent must be confirmed before submission."))
    before = team.status
    team.status = TeamStatus.SUBMITTED
    team.submitted_at = timezone.now()
    team.save(update_fields=["status", "submitted_at", "updated_at"])
    log_action(
        actor=actor,
        action="team.submitted",
        obj=team,
        before={"status": before},
        after={"status": team.status},
        request=request,
    )
    notify_user(
        team.representative_user,
        _("Application received — International Digital Law Moot"),
        _(
            'Your team application "%(name)s" has been received and will be reviewed by the '
            "Organizing Committee."
        )
        % {"name": team.name},
    )
    return team


def start_review(team: Team, actor, request=None) -> Team:
    return _transition(team, TeamStatus.UNDER_REVIEW, actor, request=request)


def return_for_correction(team: Team, actor, comment: str, request=None) -> Team:
    team.admin_comment = comment
    team.save(update_fields=["admin_comment", "updated_at"])
    team = _transition(team, TeamStatus.NEEDS_CORRECTION, actor, reason=comment, request=request)
    notify_user(
        team.representative_user,
        _("Application needs correction — International Digital Law Moot"),
        _('Your team application "%(name)s" was returned for correction:\n\n%(comment)s')
        % {"name": team.name, "comment": comment},
    )
    return team


def reject_team(team: Team, actor, reason: str, request=None) -> Team:
    team.rejection_reason = reason
    team.save(update_fields=["rejection_reason", "updated_at"])
    team = _transition(team, TeamStatus.REJECTED, actor, reason=reason, request=request)
    notify_user(
        team.representative_user,
        _("Application decision — International Digital Law Moot"),
        _('We are sorry to inform you that your team application "%(name)s" was not approved.')
        % {"name": team.name},
    )
    return team


def withdraw_team(team: Team, actor, reason: str = "", request=None) -> Team:
    return _transition(team, TeamStatus.WITHDRAWN, actor, reason=reason, request=request)


def disqualify_team(team: Team, actor, reason: str, request=None) -> Team:
    return _transition(team, TeamStatus.DISQUALIFIED, actor, reason=reason, request=request)


def approve_team(team: Team, actor, request=None) -> Team:
    """UnderReview → Approved + anonim shifr biriktirish (FR-TEAM-010)."""
    with transaction.atomic():
        team = _transition(team, TeamStatus.APPROVED, actor, request=request)
        team.approved_at = timezone.now()
        team.approved_by = actor
        team.save(update_fields=["approved_at", "approved_by", "updated_at"])
        if not team.anonymous_code:
            assign_anonymous_code(team, actor=actor, request=request)
    notify_user(
        team.representative_user,
        _("Application approved — International Digital Law Moot"),
        _(
            'Congratulations! Your team "%(name)s" has been approved. '
            "Your anonymous code is %(code)s. Use it on all submitted documents."
        )
        % {"name": team.name, "code": team.anonymous_code},
    )
    return team


def generate_anonymous_code(year: int) -> str:
    """Format: IDL-YYYY-XNNNN (masalan IDL-2026-A0047). Nom oshkor qilmaydi."""
    letter = secrets.choice(string.ascii_uppercase)
    number = secrets.randbelow(10_000)
    return f"IDL-{year}-{letter}{number:04d}"


def assign_anonymous_code(team: Team, actor=None, request=None, max_attempts: int = 50) -> str:
    """Mavsum ichida unique shifr biriktiradi; urinishlar audit bilan."""
    for __ in range(max_attempts):
        code = generate_anonymous_code(team.season.year)
        team.anonymous_code = code
        try:
            with transaction.atomic():
                team.save(update_fields=["anonymous_code", "updated_at"])
        except IntegrityError:
            continue
        log_action(
            actor=actor,
            action="team.code_assigned",
            obj=team,
            after={"anonymous_code": code},
            request=request,
        )
        return code
    raise RuntimeError("Could not generate a unique anonymous code.")


def override_anonymous_code(team: Team, new_code: str, actor, reason: str, request=None) -> Team:
    """FR-TEAM-010: shifrni qo'lda o'zgartirish — faqat admin, sabab va audit bilan."""
    if not reason.strip():
        raise ValidationError(_("Reason is required to change an anonymous code."))
    before = team.anonymous_code
    team.anonymous_code = new_code
    team.save(update_fields=["anonymous_code", "updated_at"])
    log_action(
        actor=actor,
        action="team.code_overridden",
        obj=team,
        before={"anonymous_code": before},
        after={"anonymous_code": new_code},
        reason=reason,
        request=request,
    )
    return team

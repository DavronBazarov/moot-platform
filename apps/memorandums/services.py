"""Memorandum topshirish, jarima va 24-soat qoidasi (TZ FR-MEM-001..009, BR-PEN)."""

import hashlib
import math
import re
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.audit.services import log_action
from apps.competitions.models import DeadlineType, SeasonDeadline
from apps.competitions.selectors import get_season_deadline
from apps.memorandums.models import (
    AnonymityStatus,
    Memorandum,
    MemorandumStatus,
    MemorandumVersion,
    Side,
)
from apps.notifications.services import notify_user
from apps.teams.models import Team, TeamStatus

ALLOWED_PDF_EXT = {".pdf"}
ALLOWED_EDITABLE_EXT = {".docx", ".doc"}

SIDE_DEADLINE = {
    Side.CLAIMANT: DeadlineType.CLAIMANT_MEMORANDUM,
    Side.RESPONDENT: DeadlineType.RESPONDENT_MEMORANDUM,
}


class SubmissionClosed(Exception):
    """24 soatdan ortiq kechikish — oddiy topshirish bloklangan (FR-MEM-008)."""


def get_or_create_memorandum(team: Team, side: str) -> Memorandum:
    if team.status != TeamStatus.APPROVED:
        raise ValidationError(_("Only approved teams may submit memoranda."))
    memorandum, __ = Memorandum.objects.get_or_create(season=team.season, team=team, side=side)
    return memorandum


def get_deadline(memorandum: Memorandum) -> SeasonDeadline | None:
    return get_season_deadline(memorandum.season, SIDE_DEADLINE[Side(memorandum.side)])


# -- Jarima (BR-PEN-001..003) --------------------------------------------------


def compute_late_penalty(late_minutes: int, config: dict) -> Decimal:
    """TZ BR-PEN tavsiya formulasi:

    0 daqiqa → 0; 1–60 daqiqa → 1 ball;
    undan keyin har boshlangan soatga 2 balldan.
    """
    if late_minutes <= 0:
        return Decimal("0")
    first = Decimal(str(config.get("first_hour_points", 1)))
    per_hour = Decimal(str(config.get("per_hour_points", 2)))
    if late_minutes <= 60:
        return first
    extra_hours = math.ceil((late_minutes - 60) / 60)
    return first + per_hour * extra_hours


def _checksum(django_file) -> str:
    hasher = hashlib.sha256()
    for chunk in django_file.chunks():
        hasher.update(chunk)
    return hasher.hexdigest()


def _validate_filenames(memorandum: Memorandum, pdf_name: str, editable_name: str) -> None:
    """FR-MEM-005: fayl nomida shifr bo'lishi, jamoa/OTM nomi bo'lmasligi kerak."""
    code = memorandum.team.anonymous_code
    if not code:
        raise ValidationError(_("Team has no anonymous code assigned yet."))
    forbidden_words = [w.lower() for w in re.split(r"\W+", memorandum.team.name) if len(w) > 3]
    if memorandum.team.institution:
        forbidden_words += [
            w.lower() for w in re.split(r"\W+", memorandum.team.institution.name) if len(w) > 3
        ]
    for name, allowed_exts in ((pdf_name, ALLOWED_PDF_EXT), (editable_name, ALLOWED_EDITABLE_EXT)):
        lower = name.lower()
        if not any(lower.endswith(ext) for ext in allowed_exts):
            raise ValidationError(_("File type not allowed: %(name)s") % {"name": name})
        if code.lower() not in lower:
            raise ValidationError(
                _("File name must contain your anonymous code %(code)s: %(name)s")
                % {"code": code, "name": name}
            )
        for word in forbidden_words:
            if word in lower:
                raise ValidationError(
                    _('File name must not reveal your team or university ("%(word)s"): %(name)s')
                    % {"word": word, "name": name}
                )


def upload_version(
    memorandum: Memorandum, pdf_file, editable_file, actor, request=None
) -> MemorandumVersion:
    """FR-MEM-002..004, 007, 008: yangi versiya yuklash = topshirish."""
    from apps.competitions.services import ensure_not_archived

    ensure_not_archived(memorandum.season)
    if memorandum.status == MemorandumStatus.DISQUALIFIED:
        raise SubmissionClosed(_("This memorandum is disqualified from the written stage."))

    max_mb = int(memorandum.season.settings.get("max_memorandum_mb", 20))
    for f in (pdf_file, editable_file):
        if f.size > max_mb * 1024 * 1024:
            raise ValidationError(
                _("File exceeds the %(max_mb)s MB limit: %(name)s")
                % {"max_mb": max_mb, "name": f.name}
            )

    _validate_filenames(memorandum, pdf_file.name, editable_file.name)

    now = timezone.now()
    deadline = get_deadline(memorandum)
    late_minutes = 0
    if deadline and now > deadline.ends_at:
        late_minutes = int((now - deadline.ends_at).total_seconds() // 60)
        max_hours = int(memorandum.season.scoring_config.late_penalty_config.get("max_hours", 24))
        if late_minutes > max_hours * 60 and not memorandum.late_exception_granted:
            _disqualify(memorandum, actor, late_minutes, request=request)
            raise SubmissionClosed(
                _(
                    "Submissions are closed: more than %(max_hours)s hours past the deadline. "
                    "The team is disqualified from the written stage."
                )
                % {"max_hours": max_hours}
            )

    with transaction.atomic():
        last = memorandum.versions.order_by("-version_number").first()
        version = MemorandumVersion.objects.create(
            memorandum=memorandum,
            version_number=(last.version_number + 1) if last else 1,
            pdf_file=pdf_file,
            editable_file=editable_file,
            original_pdf_name=pdf_file.name,
            original_editable_name=editable_file.name,
            pdf_size=pdf_file.size,
            editable_size=editable_file.size,
            pdf_checksum=_checksum(pdf_file),
            editable_checksum=_checksum(editable_file),
            uploaded_by=actor,
            upload_started_at=now,
        )
        penalty_config = memorandum.season.scoring_config.late_penalty_config
        memorandum.submitted_at = now
        memorandum.late_minutes = late_minutes
        if not memorandum.penalty_overridden:
            memorandum.penalty_points = compute_late_penalty(late_minutes, penalty_config)
        memorandum.status = MemorandumStatus.SUBMITTED
        memorandum.anonymity_status = AnonymityStatus.PENDING
        memorandum.save(
            update_fields=[
                "submitted_at",
                "late_minutes",
                "penalty_points",
                "status",
                "anonymity_status",
                "updated_at",
            ]
        )
        log_action(
            actor=actor,
            action="memorandum.version_uploaded",
            obj=memorandum,
            after={
                "version": version.version_number,
                "late_minutes": late_minutes,
                "penalty_points": str(memorandum.penalty_points),
            },
            request=request,
        )

    from apps.memorandums.tasks import scan_version

    scan_version.delay(str(version.pk))

    body = _(
        "Your %(side)s memorandum (version %(version)s, submission no. %(submission_no)s) "
        "was received at %(received_at)s."
    ) % {
        "side": memorandum.get_side_display(),
        "version": version.version_number,
        "submission_no": str(version.pk)[:8].upper(),
        "received_at": f"{now:%Y-%m-%d %H:%M %Z}",
    }
    if late_minutes:
        body += _(" Late by %(late_minutes)s minutes — penalty %(penalty)s points.") % {
            "late_minutes": late_minutes,
            "penalty": memorandum.penalty_points,
        }
    notify_user(
        memorandum.team.representative_user,
        _("Memorandum received") + " — International Digital Law Moot",
        body,
    )
    return version


def _disqualify(memorandum: Memorandum, actor, late_minutes: int, request=None) -> None:
    """FR-MEM-008: 24 soatdan ortiq kechikish — yozma bosqichdan chetlatish."""
    memorandum.status = MemorandumStatus.DISQUALIFIED
    memorandum.late_minutes = late_minutes
    memorandum.save(update_fields=["status", "late_minutes", "updated_at"])
    team = memorandum.team
    team.written_stage_disqualified = True
    team.save(update_fields=["written_stage_disqualified", "updated_at"])
    log_action(
        actor=actor,
        action="memorandum.disqualified",
        obj=memorandum,
        after={"late_minutes": late_minutes},
        request=request,
    )
    notify_user(
        team.representative_user,
        _("Written stage disqualification") + " — International Digital Law Moot",
        _(
            "Your team has been disqualified from the written stage: the memorandum was more "
            "than 24 hours late. You may contact the Organizing Committee."
        ),
    )


def grant_late_exception(memorandum: Memorandum, actor, reason: str, request=None) -> Memorandum:
    """FR-MEM-008: favqulodda istisno — faqat admin, audit bilan."""
    if not reason.strip():
        raise ValidationError(_("Reason is required for a late-submission exception."))
    memorandum.late_exception_granted = True
    memorandum.late_exception_reason = reason
    if memorandum.status == MemorandumStatus.DISQUALIFIED:
        memorandum.status = (
            MemorandumStatus.SUBMITTED
            if memorandum.submitted_at
            else MemorandumStatus.NOT_SUBMITTED
        )
        memorandum.team.written_stage_disqualified = False
        memorandum.team.save(update_fields=["written_stage_disqualified", "updated_at"])
    memorandum.save(
        update_fields=["late_exception_granted", "late_exception_reason", "status", "updated_at"]
    )
    log_action(
        actor=actor,
        action="memorandum.late_exception_granted",
        obj=memorandum,
        reason=reason,
        request=request,
    )
    return memorandum


def override_penalty(
    memorandum: Memorandum, points: Decimal, actor, reason: str, request=None
) -> Memorandum:
    """BR-PEN-002: admin jarimani faqat sabab bilan o'zgartiradi."""
    if not reason.strip():
        raise ValidationError(_("Reason is required to override a penalty."))
    before = memorandum.penalty_points
    memorandum.penalty_points = points
    memorandum.penalty_overridden = True
    memorandum.save(update_fields=["penalty_points", "penalty_overridden", "updated_at"])
    log_action(
        actor=actor,
        action="memorandum.penalty_overridden",
        obj=memorandum,
        before={"penalty_points": str(before)},
        after={"penalty_points": str(points)},
        reason=reason,
        request=request,
    )
    return memorandum


def extend_deadline_for_all(
    season, deadline_type: str, new_ends_at, actor, reason: str, request=None
) -> SeasonDeadline:
    """FR-MEM-009: umumiy texnik nosozlikda deadline BARCHA jamoalar uchun uzaytiriladi."""
    if not reason.strip():
        raise ValidationError(_("Reason is required to extend a deadline."))
    deadline = get_season_deadline(season, deadline_type)
    if deadline is None:
        raise ValidationError(_("No such deadline configured for this season."))
    before = deadline.ends_at
    deadline.ends_at = new_ends_at
    deadline.save(update_fields=["ends_at", "updated_at"])
    log_action(
        actor=actor,
        action="deadline.extended_for_all",
        obj=deadline,
        before={"ends_at": before.isoformat()},
        after={"ends_at": new_ends_at.isoformat()},
        reason=reason,
        request=request,
    )
    teams = Team.objects.filter(season=season, status=TeamStatus.APPROVED).select_related(
        "representative_user"
    )
    for team in teams:
        notify_user(
            team.representative_user,
            _("Deadline extended") + " — International Digital Law Moot",
            _(
                "Due to a confirmed technical issue, the deadline (%(deadline_type)s) has been "
                "extended to %(new_ends_at)s for all teams."
            )
            % {
                "deadline_type": deadline.get_type_display(),
                "new_ends_at": f"{new_ends_at:%Y-%m-%d %H:%M %Z}",
            },
        )
    return deadline


def set_anonymity_status(
    memorandum: Memorandum, status: str, actor, reason: str = "", request=None
) -> Memorandum:
    """FR-MEM-005: hakam/admin anonimlik belgisini boshqaradi."""
    before = memorandum.anonymity_status
    memorandum.anonymity_status = status
    memorandum.save(update_fields=["anonymity_status", "updated_at"])
    log_action(
        actor=actor,
        action="memorandum.anonymity_status_changed",
        obj=memorandum,
        before={"anonymity_status": before},
        after={"anonymity_status": status},
        reason=reason,
        request=request,
    )
    return memorandum

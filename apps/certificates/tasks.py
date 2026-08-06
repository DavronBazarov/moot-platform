"""Bulk certificate generation as a background Celery task (TZ FR-CER-002, §22).

Runs off the request/response cycle since a season can have hundreds of
participants/coaches/judges — `apps.certificates.management_views
.BulkGenerateView` only ever calls `.delay(...)` and returns immediately.
Each certificate is still produced through `apps.certificates.services
.generate_certificate` (serial numbering, QR, PDF render, audit log) — this
task only enumerates who is eligible and skips duplicates.
"""

from __future__ import annotations

from celery import shared_task

from apps.certificates.models import Certificate, CertificateType
from apps.certificates.services import generate_certificate


def _already_issued(season, recipient_type: str, recipient_name: str) -> bool:
    """Skips people who already have a non-revoked cert of the same type+name+season."""
    return Certificate.objects.filter(
        season=season,
        recipient_type=recipient_type,
        recipient_name=recipient_name,
        revoked_at__isnull=True,
    ).exists()


@shared_task
def bulk_generate_certificates(season_id: str, actor_id: str, base_url: str = "") -> dict:
    """Participants + coaches of APPROVED teams, and APPROVED judges (FR-CER-002)."""
    from apps.accounts.models import User
    from apps.competitions.models import Season
    from apps.judges.models import JudgeProfile, JudgeStatus
    from apps.teams.models import Coach, Team, TeamStatus

    season = Season.objects.get(pk=season_id)
    actor = User.objects.filter(pk=actor_id).first()

    created = 0
    skipped = 0

    teams = Team.objects.filter(season=season, status=TeamStatus.APPROVED).prefetch_related(
        "members"
    )
    for team in teams:
        team_label = team.anonymous_code or team.name
        for member in team.members.filter(is_active=True):
            name = f"{member.first_name} {member.last_name}".strip()
            if not name or _already_issued(season, CertificateType.PARTICIPANT, name):
                skipped += 1
                continue
            generate_certificate(
                season=season,
                recipient_type=CertificateType.PARTICIPANT,
                recipient_name=name,
                actor=actor,
                recipient_email=member.email,
                team_or_institution=team_label,
                base_url=base_url,
            )
            created += 1

        coach = Coach.objects.filter(team=team).first()
        if coach is not None:
            name = f"{coach.first_name} {coach.last_name}".strip()
            if not name or _already_issued(season, CertificateType.COACH, name):
                skipped += 1
            else:
                generate_certificate(
                    season=season,
                    recipient_type=CertificateType.COACH,
                    recipient_name=name,
                    actor=actor,
                    recipient_email=coach.email,
                    team_or_institution=team_label,
                    base_url=base_url,
                )
                created += 1

    judges = JudgeProfile.objects.filter(status=JudgeStatus.APPROVED).select_related("user")
    for judge in judges:
        name = f"{judge.user.first_name} {judge.user.last_name}".strip() or judge.user.email
        if _already_issued(season, CertificateType.JUDGE, name):
            skipped += 1
            continue
        generate_certificate(
            season=season,
            recipient_type=CertificateType.JUDGE,
            recipient_name=name,
            actor=actor,
            recipient_email=judge.user.email,
            base_url=base_url,
        )
        created += 1

    return {"created": created, "skipped": skipped}

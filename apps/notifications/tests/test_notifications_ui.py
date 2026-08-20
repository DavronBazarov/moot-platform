"""Notification cabinet UI + notification service tests (TZ FR-NOT-001..002).

Email has been removed from the project (`docs/tz-chetlashish.md`): the
cabinet is now the ONLY channel, so this module also guards the events that
used to have no in-cabinet record at all — the oral-round schedule and the
"certificate is ready" message.

Uses the real `config.urls` (ROOT_URLCONF) — no `pytest.mark.urls` override.
"""

from __future__ import annotations

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.certificates.models import Certificate, CertificateType
from apps.competitions.services import create_season_with_defaults
from apps.judges.models import JudgeProfile, JudgeStatus
from apps.notifications import services
from apps.notifications.models import Notification
from apps.oral_rounds.models import OralRound, RoundJudge, RoundStage, RoundStatus, Venue
from apps.teams.models import Team, TeamStatus

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"  # noqa: S105 — test fixture, not a real secret

# Har bir testda noyob raqam kerak — `User.phone` unique.
_PHONES = iter(f"+99890{n:07d}" for n in range(1, 10_000))


def _make_user(role: str, **overrides) -> User:
    phone = overrides.pop("phone", None) or next(_PHONES)
    return User.objects.create_user(phone=phone, password=PASSWORD, role=role, **overrides)


# -- User notification cabinet (any authenticated role, FR-NOT-002) ------------------


def test_user_sees_only_own_notifications(client):
    user = _make_user(Roles.TEAM)
    other = _make_user(Roles.TEAM)
    Notification.objects.create(user=user, title="Mine", message="hi")
    Notification.objects.create(user=other, title="Not mine", message="hi")
    client.force_login(user)

    response = client.get(reverse("notifications:list"))

    assert response.status_code == 200
    titles = [n.title for n in response.context["notifications"]]
    assert titles == ["Mine"]


def test_unread_notifications_ordered_first(client):
    user = _make_user(Roles.JUDGE)
    Notification.objects.create(user=user, title="Old read", read_at=timezone.now())
    unread = Notification.objects.create(user=user, title="Unread")
    client.force_login(user)

    response = client.get(reverse("notifications:list"))

    notifications = list(response.context["notifications"])
    assert notifications[0].pk == unread.pk


def test_mark_read(client):
    user = _make_user(Roles.TEAM)
    notification = Notification.objects.create(user=user, title="Hi")
    client.force_login(user)

    response = client.post(reverse("notifications:mark-read", args=[notification.pk]), follow=True)

    assert response.status_code == 200
    notification.refresh_from_db()
    assert notification.is_read is True


def test_mark_all_read(client):
    user = _make_user(Roles.TEAM)
    Notification.objects.create(user=user, title="One")
    Notification.objects.create(user=user, title="Two")
    client.force_login(user)

    response = client.post(reverse("notifications:mark-all-read"), follow=True)

    assert response.status_code == 200
    assert Notification.objects.filter(user=user, read_at__isnull=True).count() == 0


def test_mark_read_on_foreign_notification_is_404(client):
    owner = _make_user(Roles.TEAM)
    caller = _make_user(Roles.TEAM)
    notification = Notification.objects.create(user=owner, title="Not yours")
    client.force_login(caller)

    response = client.post(reverse("notifications:mark-read", args=[notification.pk]))

    assert response.status_code == 404
    notification.refresh_from_db()
    assert notification.is_read is False


def test_notification_str_uses_user_not_email():
    user = _make_user(Roles.TEAM, first_name="Ali", last_name="Valiyev")
    notification = Notification.objects.create(user=user, title="Hi")

    assert str(notification) == f"{user}: Hi"


# -- notify_user / notify_users (the only delivery channel now) ----------------------


def test_notify_user_without_recipient_is_a_no_op():
    assert services.notify_user(None, "Subject", "Body") is None
    assert Notification.objects.count() == 0


def test_notify_users_skips_duplicates_and_blanks():
    user = _make_user(Roles.TEAM)

    created = services.notify_users([user, user, None], "Subject", "Body")

    assert len(created) == 1
    assert Notification.objects.filter(user=user).count() == 1


# -- Oral round schedule (FR-NOT-001 — had no channel before) ------------------------


@pytest.fixture
def season():
    return create_season_with_defaults(name="S26-Notify", year=2026, slug="s26-notify")


def _make_team(season, idx: int) -> Team:
    return Team.objects.create(
        season=season,
        name=f"Very Recognisable University {idx}",
        representative_user=_make_user(Roles.TEAM),
        status=TeamStatus.APPROVED,
        anonymous_code=f"IDL-2026-A{idx:04d}",
    )


@pytest.fixture
def oral_round(season) -> OralRound:
    stage = RoundStage.objects.create(season=season, name="Qualifying", order=1)
    venue = Venue.objects.create(season=season, name="Hall A")
    round_obj = OralRound.objects.create(
        stage=stage,
        round_number=1,
        starts_at=timezone.now(),
        venue=venue,
        claimant_team=_make_team(season, 1),
        respondent_team=_make_team(season, 2),
        status=RoundStatus.SCHEDULED,
    )
    judge = JudgeProfile.objects.create(user=_make_user(Roles.JUDGE), status=JudgeStatus.APPROVED)
    RoundJudge.objects.create(oral_round=round_obj, judge=judge)
    return round_obj


def test_round_schedule_reaches_both_teams_and_the_judge(oral_round):
    services.notify_round_scheduled(oral_round)

    recipients = set(Notification.objects.values_list("user_id", flat=True))
    expected = {
        oral_round.claimant_team.representative_user_id,
        oral_round.respondent_team.representative_user_id,
        oral_round.judges.get().judge.user_id,
    }
    assert recipients == expected
    assert Notification.objects.filter(type=services.ROUND_SCHEDULE).count() == 3


def test_round_schedule_never_names_a_team_to_the_judge(oral_round):
    services.notify_round_scheduled(oral_round)
    judge_user_id = oral_round.judges.get().judge.user_id

    message = Notification.objects.get(user_id=judge_user_id).message

    assert oral_round.claimant_team.name not in message
    assert oral_round.respondent_team.name not in message
    assert oral_round.claimant_team.anonymous_code in message


def test_round_schedule_update_uses_a_different_title(oral_round):
    services.notify_round_scheduled(oral_round, updated=True)

    assert Notification.objects.filter(title="Round schedule updated").count() == 3


def test_round_schedule_survives_missing_time_and_venue(oral_round):
    oral_round.starts_at = None
    oral_round.venue = None

    services.notify_round_scheduled(oral_round)

    assert Notification.objects.count() == 3


def test_round_finalized_names_the_winner_by_code_only(oral_round):
    oral_round.winner_team = oral_round.claimant_team
    oral_round.save(update_fields=["winner_team", "updated_at"])

    services.notify_round_finalized(oral_round)

    messages = set(Notification.objects.values_list("message", flat=True))
    assert len(messages) == 1
    message = messages.pop()
    assert oral_round.claimant_team.anonymous_code in message
    assert oral_round.claimant_team.name not in message
    assert Notification.objects.filter(type=services.ROUND_RESULT).count() == 3


# -- Certificate ready (FR-NOT-001 — had no channel before) --------------------------


def test_certificate_ready_links_to_the_download(season):
    user = _make_user(Roles.TEAM)
    certificate = Certificate.objects.create(
        season=season,
        recipient_type=CertificateType.PARTICIPANT,
        recipient_name="Ali Valiyev",
        serial_number="IDL-2026-0001",
        verification_code="a" * 32,
    )

    notification = services.notify_certificate_ready(user, certificate)

    assert notification is not None
    assert notification.type == services.CERTIFICATE
    assert certificate.serial_number in notification.message
    assert notification.url == reverse(
        "certificates:download", args=[certificate.verification_code]
    )


def test_certificate_ready_without_a_user_is_a_no_op(season):
    certificate = Certificate.objects.create(
        season=season,
        recipient_type=CertificateType.COACH,
        recipient_name="Coach With No Cabinet",
        serial_number="IDL-2026-0002",
        verification_code="b" * 32,
    )

    assert services.notify_certificate_ready(None, certificate) is None
    assert Notification.objects.count() == 0

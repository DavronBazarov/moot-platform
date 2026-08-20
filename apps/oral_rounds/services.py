"""Og'zaki raundlar: pairing, hakamlar, server-side taymer, baholash (TZ FR-RND/TIM/OEV)."""

import hashlib
import hmac
import secrets
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.audit.services import log_action
from apps.judges.models import JudgeProfile, JudgeStatus
from apps.judges.services import has_conflict_with_team
from apps.oral_rounds.models import (
    DEFAULT_TIMER_SEGMENTS,
    ORAL_CRITERIA_MAX,
    OralEvaluation,
    OralRound,
    RoundJudge,
    RoundStage,
    RoundStatus,
    SpeakerEvaluation,
    TimerSession,
    TimerStatus,
)
from apps.teams.models import Team, TeamStatus

# -- Pairing (FR-RND-002, 003) -------------------------------------------------


def _previous_opponents(season) -> set[frozenset]:
    pairs = OralRound.objects.filter(stage__season=season).values_list(
        "claimant_team_id", "respondent_team_id"
    )
    return {frozenset(p) for p in pairs}


def _role_counts(season) -> dict:
    counts: dict = {}
    for claimant_id, respondent_id in OralRound.objects.filter(stage__season=season).values_list(
        "claimant_team_id", "respondent_team_id"
    ):
        counts.setdefault(claimant_id, [0, 0])[0] += 1
        counts.setdefault(respondent_id, [0, 0])[1] += 1
    return counts


def generate_qualifying_pairings(stage: RoundStage, actor, request=None) -> dict:
    """TZ FR-RND-002: random pairing — OTM ajratish, rol balansi, takror oldini olish."""
    if stage.rounds.exists():
        raise ValidationError(_("This stage already has rounds. Delete them first."))
    teams = list(
        Team.objects.filter(
            season=stage.season,
            status=TeamStatus.APPROVED,
        ).select_related("institution")
    )
    if len(teams) < 2:
        raise ValidationError(_("At least two eligible teams are required."))

    previous = _previous_opponents(stage.season)
    roles = _role_counts(stage.season)

    # Tasodifiy aralashtirish (secrets bilan)
    shuffled = teams[:]
    for i in range(len(shuffled) - 1, 0, -1):
        j = secrets.randbelow(i + 1)
        shuffled[i], shuffled[j] = shuffled[j], shuffled[i]

    pairs, leftover = [], []
    used: set = set()
    for team in shuffled:
        if team.pk in used:
            continue
        # nomzod: boshqa OTM + oldin uchrashmagan; bo'lmasa har qanday bo'sh jamoa
        candidate = None
        for other in shuffled:
            if other.pk == team.pk or other.pk in used:
                continue
            same_inst = (
                team.institution_id
                and other.institution_id
                and team.institution_id == other.institution_id
            )
            met_before = frozenset({team.pk, other.pk}) in previous
            if not same_inst and not met_before:
                candidate = other
                break
        if candidate is None:
            for other in shuffled:
                if other.pk != team.pk and other.pk not in used:
                    candidate = other
                    break
        if candidate is None:
            leftover.append(team)
            continue
        used.add(team.pk)
        used.add(candidate.pk)
        pairs.append((team, candidate))

    created = []
    with transaction.atomic():
        for number, (a, b) in enumerate(pairs, start=1):
            # rol balansi: claimant bo'lgan soni kamrog'i claimant bo'ladi
            a_claims = roles.get(a.pk, [0, 0])[0]
            b_claims = roles.get(b.pk, [0, 0])[0]
            claimant, respondent = (a, b) if a_claims <= b_claims else (b, a)
            oral_round = OralRound.objects.create(
                stage=stage,
                round_number=number,
                claimant_team=claimant,
                respondent_team=respondent,
            )
            created.append(oral_round)
        log_action(
            actor=actor,
            action="rounds.pairings_generated",
            obj=stage,
            after={"count": len(created), "method": "random"},
            request=request,
        )
    unpaired = [t.anonymous_code for t in leftover]
    return {"created": len(created), "unpaired": unpaired}


def generate_seeded_pairings(stage: RoundStage, ranked_team_ids: list, actor, request=None) -> dict:
    """TZ FR-RND-003: seed bo'yicha (1 - oxirgi, 2 - oxirgidan oldingi...)."""
    if stage.rounds.exists():
        raise ValidationError(_("This stage already has rounds. Delete them first."))
    teams = {t.pk: t for t in Team.objects.filter(pk__in=ranked_team_ids)}
    ordered = [teams[pk] for pk in ranked_team_ids if pk in teams]
    if len(ordered) < 2 or len(ordered) % 2 != 0:
        raise ValidationError(_("Seeded pairing requires an even number of teams."))

    created = []
    with transaction.atomic():
        half = len(ordered) // 2
        for i in range(half):
            top, bottom = ordered[i], ordered[-(i + 1)]
            oral_round = OralRound.objects.create(
                stage=stage,
                round_number=i + 1,
                claimant_team=top,
                respondent_team=bottom,
            )
            created.append(oral_round)
        log_action(
            actor=actor,
            action="rounds.pairings_generated",
            obj=stage,
            after={"count": len(created), "method": "seed"},
            request=request,
        )
    return {"created": len(created), "unpaired": []}


# -- Raund hakamlari (FR-RND-006) ----------------------------------------------


def assign_round_judges(oral_round: OralRound, actor, request=None) -> list:
    """Toq sonli hakam biriktiradi: conflict yo'q, yuklama limiti, teng taqsimot."""
    stage = oral_round.stage
    needed = stage.judge_count - oral_round.judges.count()
    if needed <= 0:
        return []
    if stage.judge_count % 2 == 0:
        raise ValidationError(_("Judge count per round must be odd (FR-RND-006)."))

    season = stage.season
    load = {
        r["judge_id"]: r["n"]
        for r in RoundJudge.objects.filter(oral_round__stage__season=season)
        .values("judge_id")
        .annotate(n=Count("id"))
    }
    existing = set(oral_round.judges.values_list("judge_id", flat=True))
    candidates = sorted(
        JudgeProfile.objects.filter(status=JudgeStatus.APPROVED).select_related("user"),
        key=lambda j: (load.get(j.pk, 0), secrets.randbelow(1000)),
    )
    picked = []
    for judge in candidates:
        if len(picked) == needed:
            break
        if judge.pk in existing:
            continue
        if load.get(judge.pk, 0) >= judge.max_oral_rounds:
            continue
        if has_conflict_with_team(judge, oral_round.claimant_team) or has_conflict_with_team(
            judge, oral_round.respondent_team
        ):
            continue
        picked.append(judge)

    if len(picked) < needed:
        raise ValidationError(
            _("Only %(picked)s eligible judges found, %(needed)s required.")
            % {"picked": len(picked), "needed": needed}
        )

    created = []
    with transaction.atomic():
        for idx, judge in enumerate(picked):
            is_presiding = idx == 0 and not oral_round.judges.filter(is_presiding=True).exists()
            created.append(
                RoundJudge.objects.create(
                    oral_round=oral_round, judge=judge, is_presiding=is_presiding
                )
            )
        log_action(
            actor=actor,
            action="rounds.judges_assigned",
            obj=oral_round,
            after={"judges": [j.user.phone for j in picked]},
            request=request,
        )
    return created


# -- Taymer (FR-TIM-001..004, §6.6) --------------------------------------------


def create_timers(oral_round: OralRound) -> list:
    """Standart segmentlar; mavsum sozlamasidan o'zgartirilishi mumkin."""
    overrides = oral_round.stage.season.settings.get("oral_timer_seconds", {})
    timers = []
    for segment, default_seconds in DEFAULT_TIMER_SEGMENTS.items():
        timer, __ = TimerSession.objects.get_or_create(
            oral_round=oral_round,
            segment=segment,
            defaults={"allocated_seconds": int(overrides.get(segment, default_seconds))},
        )
        timers.append(timer)
    return timers


def issue_operator_token(oral_round: OralRound, actor, hours: int = 8, request=None) -> str:
    """§6.6: cheklangan muddatli operator havolasi. Xom token faqat bir marta ko'rsatiladi."""
    raw = secrets.token_urlsafe(32)
    oral_round.operator_token_hash = hashlib.sha256(raw.encode()).hexdigest()
    oral_round.operator_token_expires_at = timezone.now() + timedelta(hours=hours)
    oral_round.save(
        update_fields=["operator_token_hash", "operator_token_expires_at", "updated_at"]
    )
    log_action(
        actor=actor,
        action="rounds.operator_token_issued",
        obj=oral_round,
        after={"expires_at": oral_round.operator_token_expires_at.isoformat()},
        request=request,
    )
    return raw


def verify_operator_token(oral_round: OralRound, raw: str) -> bool:
    """Token tekshiruvi: muddat MAJBURIY, taqqoslash constant-time (§6.6)."""
    if not oral_round.operator_token_hash or not raw:
        return False
    expires_at = oral_round.operator_token_expires_at
    if not expires_at or expires_at < timezone.now():
        return False
    return hmac.compare_digest(
        hashlib.sha256(raw.encode()).hexdigest(), oral_round.operator_token_hash
    )


def elapsed_seconds(timer: TimerSession) -> int:
    """Server hisobidagi real o'tgan vaqt (FR-TIM-003)."""
    if timer.started_at is None:
        return 0
    end = timer.finished_at or timezone.now()
    total = (end - timer.started_at).total_seconds() - timer.paused_seconds
    if timer.status == TimerStatus.PAUSED and timer.last_paused_at:
        total -= (end - timer.last_paused_at).total_seconds()
    return max(0, int(total))


def timer_action(timer: TimerSession, action: str, operator: str = "") -> TimerSession:
    """Start/Pause/Resume/Finish/Reset — hammasi server vaqti bilan, audit_data'ga yoziladi."""
    now = timezone.now()
    if action == "start":
        if timer.status != TimerStatus.IDLE:
            raise ValidationError(_("Timer already started."))
        timer.started_at = now
        timer.status = TimerStatus.RUNNING
    elif action == "pause":
        if timer.status != TimerStatus.RUNNING:
            raise ValidationError(_("Timer is not running."))
        timer.last_paused_at = now
        timer.status = TimerStatus.PAUSED
    elif action == "resume":
        if timer.status != TimerStatus.PAUSED:
            raise ValidationError(_("Timer is not paused."))
        timer.paused_seconds += int((now - timer.last_paused_at).total_seconds())
        timer.last_paused_at = None
        timer.status = TimerStatus.RUNNING
    elif action == "finish":
        if timer.status not in (TimerStatus.RUNNING, TimerStatus.PAUSED):
            raise ValidationError(_("Timer is not active."))
        if timer.status == TimerStatus.PAUSED and timer.last_paused_at:
            timer.paused_seconds += int((now - timer.last_paused_at).total_seconds())
            timer.last_paused_at = None
        timer.finished_at = now
        timer.status = TimerStatus.FINISHED
    elif action == "reset":
        timer.started_at = None
        timer.finished_at = None
        timer.paused_seconds = 0
        timer.last_paused_at = None
        timer.status = TimerStatus.IDLE
    else:
        raise ValidationError(_("Unknown timer action: %(action)s") % {"action": action})

    timer.audit_data = [
        *timer.audit_data,
        {"action": action, "at": now.isoformat(), "by": operator},
    ]
    timer.save()
    return timer


# -- Og'zaki baholash (FR-OEV) --------------------------------------------------


def _validate_oral_scores(scores: dict, season) -> Decimal:
    step = season.scoring_config.decimal_step
    total = Decimal("0")
    for field, max_value in ORAL_CRITERIA_MAX.items():
        value = scores.get(field)
        if value is None:
            raise ValidationError(_("Score required: %(field)s") % {"field": field})
        value = Decimal(str(value))
        if value < 0 or value > max_value:
            raise ValidationError(
                _("%(field)s must be between 0 and %(max_value)s.")
                % {"field": field, "max_value": max_value}
            )
        if step and (value % step) != 0:
            raise ValidationError(
                _("%(field)s must be in steps of %(step)s.") % {"field": field, "step": step}
            )
        total += value
    return total


def submit_oral_evaluation(
    oral_round: OralRound,
    judge: JudgeProfile,
    team: Team,
    scores: dict,
    comments: str,
    actor,
    speaker_scores: list | None = None,
    request=None,
) -> OralEvaluation:
    """FR-OEV-001,002: raunddagi bitta jamoa uchun hakam bahosi + notiq ballari."""
    if not oral_round.judges.filter(judge=judge).exists():
        raise ValidationError(_("Judge is not assigned to this round."))
    if team.pk not in (oral_round.claimant_team_id, oral_round.respondent_team_id):
        raise ValidationError(_("Team is not part of this round."))

    evaluation, __ = OralEvaluation.objects.get_or_create(
        oral_round=oral_round, judge=judge, team=team
    )
    if evaluation.is_submitted:
        raise ValidationError(_("Submitted oral evaluation cannot be changed."))

    total = _validate_oral_scores(scores, oral_round.stage.season)
    for field in ORAL_CRITERIA_MAX:
        setattr(evaluation, field, Decimal(str(scores[field])))
    evaluation.total_score = total
    evaluation.comments = comments
    evaluation.submitted_at = timezone.now()
    evaluation.save()

    for row in speaker_scores or []:
        member = row["team_member"]
        if member.team_id != team.pk:
            raise ValidationError(_("Speaker does not belong to this team."))
        SpeakerEvaluation.objects.update_or_create(
            oral_evaluation=evaluation,
            team_member=member,
            defaults={
                "score": Decimal(str(row["score"])),
                "notes": row.get("notes", ""),
                "eligible_for_best_speaker": row.get("eligible", True),
            },
        )

    log_action(
        actor=actor,
        action="oral_evaluation.submitted",
        obj=evaluation,
        after={"team": team.anonymous_code, "total": str(total)},
        request=request,
    )
    if oral_round.status in (RoundStatus.COMPLETED, RoundStatus.IN_PROGRESS):
        oral_round.status = RoundStatus.SCORES_PENDING
        oral_round.save(update_fields=["status", "updated_at"])
    return evaluation


def round_team_average(oral_round: OralRound, team: Team) -> Decimal | None:
    """FR-OEV-003: jamoaning raund balli — hakamlar jami ballarining o'rtachasi."""
    totals = list(
        OralEvaluation.objects.filter(
            oral_round=oral_round, team=team, submitted_at__isnull=False
        ).values_list("total_score", flat=True)
    )
    if not totals:
        return None
    return sum(totals) / len(totals)


def suggest_winner(oral_round: OralRound) -> Team | None:
    """FR-OEV-004: tizim taklifi — yuqori o'rtacha; admin tasdiqlaydi."""
    claimant_avg = round_team_average(oral_round, oral_round.claimant_team)
    respondent_avg = round_team_average(oral_round, oral_round.respondent_team)
    if claimant_avg is None or respondent_avg is None:
        return None
    if claimant_avg == respondent_avg:
        return None
    return oral_round.claimant_team if claimant_avg > respondent_avg else oral_round.respondent_team


def finalize_round(
    oral_round: OralRound, actor, winner: Team | None = None, request=None
) -> OralRound:
    """G'olibni tasdiqlash: hamma hakam ikkala jamoani baholagan bo'lishi shart."""
    expected = oral_round.judges.count() * 2
    submitted = OralEvaluation.objects.filter(
        oral_round=oral_round, submitted_at__isnull=False
    ).count()
    if submitted < expected:
        raise ValidationError(
            _("Not all evaluations are submitted (%(submitted)s/%(expected)s).")
            % {"submitted": submitted, "expected": expected}
        )
    winner = winner or suggest_winner(oral_round)
    if winner is None:
        raise ValidationError(_("Tie or missing scores — admin must choose the winner explicitly."))
    if winner.pk not in (oral_round.claimant_team_id, oral_round.respondent_team_id):
        raise ValidationError(_("Winner must be one of the round's teams."))
    oral_round.winner_team = winner
    oral_round.status = RoundStatus.FINALIZED
    oral_round.finalized_at = timezone.now()
    oral_round.save(update_fields=["winner_team", "status", "finalized_at", "updated_at"])
    log_action(
        actor=actor,
        action="rounds.finalized",
        obj=oral_round,
        after={"winner": winner.anonymous_code},
        request=request,
    )
    return oral_round

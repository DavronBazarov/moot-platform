"""Yakuniy reyting hisoblari — 30/70, tie-break, workflow (TZ FR-RES-001..006).

Barcha hisoblar serverda, Decimal bilan (TZ §10.18). Frontenddan kelgan
tayyor qiymatlarga hech qachon ishonilmaydi (§10.19).
"""

from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.appeals.models import Penalty
from apps.audit.services import log_action
from apps.memorandums.models import Memorandum, MemorandumStatus, Side
from apps.notifications.services import notify_user
from apps.oral_rounds.models import OralRound, RoundStatus, StageType
from apps.results.models import ResultStatus, TeamSeasonResult
from apps.teams.models import Team, TeamStatus
from apps.written_evaluations.services import memorandum_written_score

TWO_PLACES = Decimal("0.01")


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def team_written_component(team: Team) -> dict:
    """FR-RES-002: (Claimant final + Respondent final) / 2, keyin foizga normalizatsiya."""
    config = team.season.scoring_config
    finals = []
    for side in (Side.CLAIMANT, Side.RESPONDENT):
        memorandum = Memorandum.objects.filter(
            season=team.season, team=team, side=side, status=MemorandumStatus.SUBMITTED
        ).first()
        if memorandum is None:
            return {"complete": False, "raw": None, "percent": None}
        score = memorandum_written_score(memorandum)
        if not score["complete"]:
            return {"complete": False, "raw": None, "percent": None}
        finals.append(score["final"])
    raw = (finals[0] + finals[1]) / 2
    percent = raw / config.written_max_score * 100
    return {"complete": True, "raw": _quantize(raw), "percent": _quantize(percent)}


def team_oral_component(team: Team) -> dict:
    """FR-RES-003: saralash raundlari o'rtachasi, 100 foizga normalizatsiya."""
    from apps.oral_rounds.services import round_team_average

    config = team.season.scoring_config
    rounds = OralRound.objects.filter(
        stage__season=team.season,
        stage__type=StageType.QUALIFYING,
        status=RoundStatus.FINALIZED,
    ).filter(models_q_team(team))
    averages = []
    for oral_round in rounds:
        average = round_team_average(oral_round, team)
        if average is not None:
            averages.append(average)
    if not averages:
        return {"complete": False, "raw": None, "percent": None}
    raw = sum(averages) / len(averages)
    percent = raw / config.oral_max_score * 100
    return {"complete": True, "raw": _quantize(raw), "percent": _quantize(percent)}


def models_q_team(team):
    from django.db.models import Q

    return Q(claimant_team=team) | Q(respondent_team=team)


def team_wins(team: Team) -> int:
    return OralRound.objects.filter(
        stage__season=team.season, status=RoundStatus.FINALIZED, winner_team=team
    ).count()


def extra_penalties(team: Team) -> Decimal:
    """E'tiroz va boshqa faol jarimalar (memorandum kechikish jarimasi allaqachon
    yozma balldan ayirilgan — BR-PEN-004)."""
    total = Penalty.objects.filter(team=team, season=team.season, is_active=True).aggregate(
        s=Sum("points")
    )["s"]
    return total or Decimal("0")


def calculate_team_result(team: Team) -> TeamSeasonResult:
    """FR-RES-004: final_score = written% * w + oral% * w, Decimal, 2 kasr."""
    config = team.season.scoring_config
    written = team_written_component(team)
    oral = team_oral_component(team)
    penalties = extra_penalties(team)

    final_score = None
    if written["complete"] and oral["complete"]:
        final_score = _quantize(
            written["percent"] * config.written_weight / 100
            + oral["percent"] * config.oral_weight / 100
            - penalties
        )
        final_score = max(Decimal("0"), final_score)

    result, __ = TeamSeasonResult.objects.update_or_create(
        season=team.season,
        team=team,
        defaults={
            "written_raw": written["raw"],
            "written_percent": written["percent"],
            "oral_raw": oral["raw"],
            "oral_percent": oral["percent"],
            "penalty_points": penalties,
            "final_score": final_score,
            "wins": team_wins(team),
            "status": ResultStatus.CALCULATED,
            "calculated_at": timezone.now(),
        },
    )
    return result


def _tie_break_key(result: TeamSeasonResult, order: list[str]):
    mapping = {
        "oral": result.oral_percent or Decimal("-1"),
        "written": result.written_percent or Decimal("-1"),
        "wins": Decimal(result.wins),
    }
    return tuple(-(mapping.get(name, Decimal("0"))) for name in order)


def calculate_season_results(season, actor, request=None) -> list[TeamSeasonResult]:
    """Barcha jamoalar uchun hisoblab, tie-break bilan saralaydi (FR-RES-005)."""
    teams = Team.objects.filter(
        season=season, status=TeamStatus.APPROVED, written_stage_disqualified=False
    )
    results = [calculate_team_result(team) for team in teams]
    order = season.scoring_config.tie_break_config or ["oral", "written", "wins"]
    tie_order = [name for name in order if name in ("oral", "written", "wins")]

    def sort_key(result: TeamSeasonResult):
        primary = -(result.final_score if result.final_score is not None else Decimal("-1"))
        return (primary, *_tie_break_key(result, tie_order))

    ranked = sorted(results, key=sort_key)
    with transaction.atomic():
        for position, result in enumerate(ranked, start=1):
            tie_broken_by = ""
            if position > 1:
                previous = ranked[position - 2]
                if previous.final_score == result.final_score:
                    for name in tie_order:
                        if _tie_break_key(previous, [name]) != _tie_break_key(result, [name]):
                            tie_broken_by = name
                            break
                    else:
                        tie_broken_by = "admin_decision_required"
            result.rank = position
            result.tie_broken_by = tie_broken_by
            result.save(update_fields=["rank", "tie_broken_by", "updated_at"])
    log_action(
        actor=actor,
        action="results.calculated",
        obj=season,
        after={"teams": len(ranked)},
        request=request,
    )
    return ranked


def set_results_status(season, new_status: str, actor, request=None) -> int:
    """FR-RES-006: Calculated → Under Review → Approved → Published."""
    order = [
        ResultStatus.CALCULATED,
        ResultStatus.UNDER_REVIEW,
        ResultStatus.APPROVED,
        ResultStatus.PUBLISHED,
    ]
    results = TeamSeasonResult.objects.filter(season=season)
    if not results.exists():
        raise ValidationError(_("No calculated results for this season."))
    current_statuses = set(results.values_list("status", flat=True))
    if len(current_statuses) != 1:
        raise ValidationError(_("Results are in mixed states — recalculate first."))
    current = current_statuses.pop()
    if order.index(new_status) != order.index(current) + 1:
        raise ValidationError(
            _("Cannot move results from %(current)s to %(new)s.")
            % {"current": current, "new": new_status}
        )

    now = timezone.now()
    updates = {"status": new_status, "updated_at": now}
    if new_status == ResultStatus.APPROVED:
        updates["approved_at"] = now
    if new_status == ResultStatus.PUBLISHED:
        updates["published_at"] = now
    count = results.update(**updates)
    log_action(
        actor=actor,
        action=f"results.{new_status}",
        obj=season,
        after={"count": count},
        request=request,
    )
    if new_status == ResultStatus.PUBLISHED:
        for result in TeamSeasonResult.objects.filter(season=season).select_related(
            "team__representative_user"
        ):
            notify_user(
                result.team.representative_user,
                _("Results published — International Digital Law Moot"),
                _("The final results have been published. Your team ranked #%(rank)s.")
                % {"rank": result.rank},
            )
    return count

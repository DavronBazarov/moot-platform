from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.models import BaseModel
from apps.competitions.models import Season
from apps.judges.models import JudgeProfile
from apps.teams.models import Team, TeamMember


class StageType(models.TextChoices):
    QUALIFYING = "qualifying", _("Qualifying")
    QUARTERFINAL = "quarterfinal", _("Quarterfinal")
    SEMIFINAL = "semifinal", _("Semifinal")
    FINAL = "final", _("Final")
    OTHER = "other", _("Other")


class PairingMethod(models.TextChoices):
    RANDOM = "random", _("Random Draw")
    SEED = "seed", _("Seeded by Ranking")
    MANUAL = "manual", _("Manual / Admin Draw")


class RoundStage(BaseModel):
    """TZ FR-RND-001: bosqich (saralash, chorak final, yarim final, final...)."""

    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="stages")
    name = models.CharField(_("name"), max_length=100)
    order = models.PositiveSmallIntegerField(_("order"), default=0)
    type = models.CharField(
        _("type"), max_length=20, choices=StageType.choices, default=StageType.QUALIFYING
    )
    pairing_method = models.CharField(
        _("pairing method"),
        max_length=20,
        choices=PairingMethod.choices,
        default=PairingMethod.RANDOM,
    )
    judge_count = models.PositiveSmallIntegerField(
        _("number of judges"), default=3
    )  # FR-RND-006: toq son
    advances_count = models.PositiveSmallIntegerField(
        _("number of advancing teams"), null=True, blank=True
    )

    class Meta:
        ordering = ["order"]
        constraints = [models.UniqueConstraint(fields=["season", "order"], name="uniq_stage_order")]

    def __str__(self) -> str:
        return f"{self.season.year} — {self.name}"


class Venue(BaseModel):
    class VenueType(models.TextChoices):
        OFFLINE = "offline", _("Offline")
        ONLINE = "online", _("Online")
        HYBRID = "hybrid", _("Hybrid")

    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="venues")
    name = models.CharField(_("name"), max_length=255)
    room = models.CharField(_("room"), max_length=100, blank=True)
    type = models.CharField(
        _("type"), max_length=20, choices=VenueType.choices, default=VenueType.OFFLINE
    )
    meeting_url = models.URLField(
        _("meeting link"), blank=True
    )  # FR-RND-005: tashqi videoaloqa havolasi
    notes = models.TextField(_("note"), blank=True)

    def __str__(self) -> str:
        return self.name


class RoundStatus(models.TextChoices):
    """TZ §11.4 raund holat mashinasi."""

    DRAFT = "draft", _("Draft")
    SCHEDULED = "scheduled", _("Scheduled")
    READY = "ready", _("Ready")
    IN_PROGRESS = "in_progress", _("In Progress")
    COMPLETED = "completed", _("Completed")
    SCORES_PENDING = "scores_pending", _("Scores Pending")
    FINALIZED = "finalized", _("Finalized")


class OralRound(BaseModel):
    """TZ FR-RND-004: bitta og'zaki raund (juftlik)."""

    stage = models.ForeignKey(
        RoundStage, on_delete=models.CASCADE, related_name="rounds", verbose_name=_("stage")
    )
    round_number = models.PositiveSmallIntegerField(_("round number"))
    starts_at = models.DateTimeField(_("starts at"), null=True, blank=True)
    venue = models.ForeignKey(
        Venue,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="rounds",
        verbose_name=_("venue"),
    )
    claimant_team = models.ForeignKey(
        Team,
        on_delete=models.CASCADE,
        related_name="rounds_as_claimant",
        verbose_name=_("claimant team"),
    )
    respondent_team = models.ForeignKey(
        Team,
        on_delete=models.CASCADE,
        related_name="rounds_as_respondent",
        verbose_name=_("respondent team"),
    )
    status = models.CharField(max_length=20, choices=RoundStatus.choices, default=RoundStatus.DRAFT)
    winner_team = models.ForeignKey(
        Team, null=True, blank=True, on_delete=models.SET_NULL, related_name="rounds_won"
    )
    finalized_at = models.DateTimeField(null=True, blank=True)
    # §6.6: raund taymer operatori uchun cheklangan muddatli token
    operator_token_hash = models.CharField(max_length=64, blank=True)
    operator_token_expires_at = models.DateTimeField(null=True, blank=True)
    operator_name = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["stage__order", "round_number"]
        constraints = [
            models.UniqueConstraint(fields=["stage", "round_number"], name="uniq_round_number")
        ]

    def __str__(self) -> str:
        return f"{self.stage.name} R{self.round_number}"


class RoundJudge(BaseModel):
    oral_round = models.ForeignKey(OralRound, on_delete=models.CASCADE, related_name="judges")
    judge = models.ForeignKey(JudgeProfile, on_delete=models.CASCADE, related_name="oral_rounds")
    is_presiding = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["oral_round", "judge"], name="uniq_round_judge")
        ]

    def __str__(self) -> str:
        return f"{self.oral_round} — {self.judge}"


class TimerSegment(models.TextChoices):
    CLAIMANT_MAIN = "claimant_main", _("Claimant — Main (15 min)")
    CLAIMANT_REBUTTAL = "claimant_rebuttal", _("Claimant — Rebuttal (3 min)")
    RESPONDENT_MAIN = "respondent_main", _("Respondent — Main (15 min)")
    RESPONDENT_FINAL = "respondent_final", _("Respondent — Final Reply (3 min)")


class TimerStatus(models.TextChoices):
    IDLE = "idle", _("Idle")
    RUNNING = "running", _("Running")
    PAUSED = "paused", _("Paused")
    FINISHED = "finished", _("Finished")


class TimerSession(BaseModel):
    """TZ FR-TIM-003: server hisobiga bog'langan taymer — reload'da tiklanadi."""

    oral_round = models.ForeignKey(OralRound, on_delete=models.CASCADE, related_name="timers")
    segment = models.CharField(max_length=30, choices=TimerSegment.choices)
    allocated_seconds = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=TimerStatus.choices, default=TimerStatus.IDLE)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    paused_seconds = models.PositiveIntegerField(default=0)
    last_paused_at = models.DateTimeField(null=True, blank=True)
    audit_data = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(fields=["oral_round", "segment"], name="uniq_timer_segment")
        ]

    def __str__(self) -> str:
        return f"{self.oral_round} — {self.get_segment_display()}"


class OralEvaluation(BaseModel):
    """TZ FR-OEV-001: og'zaki baholash varaqasi (5 mezon × 15 = 75)."""

    oral_round = models.ForeignKey(OralRound, on_delete=models.CASCADE, related_name="evaluations")
    judge = models.ForeignKey(
        JudgeProfile, on_delete=models.CASCADE, related_name="oral_evaluations"
    )
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="oral_evaluations")
    legal_knowledge_score = models.DecimalField(
        max_digits=4, decimal_places=2, null=True, blank=True
    )
    answers_score = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    advocacy_score = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    rebuttal_score = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    etiquette_score = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    total_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    comments = models.TextField(blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["oral_round", "judge", "team"], name="uniq_oral_evaluation"
            )
        ]

    @property
    def is_submitted(self) -> bool:
        return self.submitted_at is not None

    def __str__(self) -> str:
        return f"{self.oral_round} — {self.judge} → {self.team.anonymous_code}"


class SpeakerEvaluation(BaseModel):
    """TZ FR-OEV-002: notiq bo'yicha individual ball (best speaker uchun)."""

    oral_evaluation = models.ForeignKey(
        OralEvaluation, on_delete=models.CASCADE, related_name="speakers"
    )
    team_member = models.ForeignKey(
        TeamMember, on_delete=models.CASCADE, related_name="speaker_evaluations"
    )
    score = models.DecimalField(max_digits=5, decimal_places=2)
    notes = models.CharField(max_length=255, blank=True)
    eligible_for_best_speaker = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["oral_evaluation", "team_member"], name="uniq_speaker_evaluation"
            )
        ]

    def __str__(self) -> str:
        return f"{self.team_member} — {self.score}"


ORAL_CRITERIA_MAX = {
    "legal_knowledge_score": 15,
    "answers_score": 15,
    "advocacy_score": 15,
    "rebuttal_score": 15,
    "etiquette_score": 15,
}

DEFAULT_TIMER_SEGMENTS = {
    TimerSegment.CLAIMANT_MAIN: 15 * 60,
    TimerSegment.CLAIMANT_REBUTTAL: 3 * 60,
    TimerSegment.RESPONDENT_MAIN: 15 * 60,
    TimerSegment.RESPONDENT_FINAL: 3 * 60,
}


# Fields referenced by settings.AUTH_USER_MODEL to silence unused import warnings
_USER_MODEL = settings.AUTH_USER_MODEL

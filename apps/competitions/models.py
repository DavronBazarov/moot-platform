from decimal import Decimal

from django.db import models, transaction
from django.utils.translation import gettext_lazy as _

from apps.common.i18n_fields import TranslatedText
from apps.common.models import BaseModel


class SeasonStatus(models.TextChoices):
    """TZ FR-SEA-002: mavsum holat mashinasi (8 holat)."""

    DRAFT = "draft", _("Draft")
    REGISTRATION_OPEN = "registration_open", _("Registration Open")
    REGISTRATION_CLOSED = "registration_closed", _("Registration Closed")
    WRITTEN_STAGE = "written_stage", _("Written Stage")
    ORAL_STAGE = "oral_stage", _("Oral Stage")
    RESULTS_PENDING = "results_pending", _("Results Pending")
    PUBLISHED = "published", _("Published")
    ARCHIVED = "archived", _("Archived")


class Season(BaseModel):
    """TZ FR-SEA-001,002,004: bir tanlov mavsumi va uning holati."""

    name = models.CharField(_("name"), max_length=255)
    year = models.PositiveIntegerField(_("year"))
    slug = models.SlugField(_("slug"), max_length=255, unique=True)
    description = models.TextField(_("description"), blank=True)
    timezone = models.CharField(_("timezone"), max_length=50, default="Asia/Tashkent")
    language = models.CharField(_("language"), max_length=10, default="en")
    status = models.CharField(
        _("status"), max_length=30, choices=SeasonStatus.choices, default=SeasonStatus.DRAFT
    )
    starts_at = models.DateTimeField(_("starts at"), null=True, blank=True)
    ends_at = models.DateTimeField(_("ends at"), null=True, blank=True)
    is_current = models.BooleanField(_("current season"), default=False)
    # TZ §12.2: mavsumga xos sozlamalar (masalan, max_teams_per_university=1)
    settings = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-year"]
        constraints = [
            # `save()` below already clears the flag elsewhere, but that only
            # holds for code that goes through it. `update()`, `bulk_create()`
            # and raw SQL do not, and two current seasons make the public site
            # pick one at random. The database refuses instead.
            models.UniqueConstraint(
                fields=["is_current"],
                condition=models.Q(is_current=True),
                name="one_current_season",
            )
        ]

    def __str__(self) -> str:
        return self.name

    def validate_constraints(self, exclude=None) -> None:
        """Skip the Python-side check for `one_current_season`.

        `validate_constraints()` compares the row being saved against the
        database as it is *before* the save, and `save()` below moves the flag
        rather than adding a second one — a sequence the pre-check cannot
        model. Left in, marking a new season current through the form fails
        with "Constraint one_current_season is violated" while the old season
        still holds the flag it is about to give up.

        The constraint itself stays: the database is still the thing that
        enforces it, on every write, including the ones that never call
        `save()`.
        """
        exclude = set(exclude or ())
        exclude.add("is_current")
        super().validate_constraints(exclude=exclude)

    def save(self, *args, **kwargs) -> None:
        """Bitta `is_current=True` mavsum invariantini saqlaydi (atomik).

        Cheklov `Meta.constraints` da ham bor — bu yerdagi tozalash uni
        buzmaydi, chunki boshqa mavsumlar AVVAL `False` ga o'tkaziladi.
        """
        if self.is_current:
            with transaction.atomic():
                Season.objects.exclude(pk=self.pk).filter(is_current=True).update(is_current=False)
                super().save(*args, **kwargs)
        else:
            super().save(*args, **kwargs)


class DeadlineType(models.TextChoices):
    """TZ FR-SEA-003: mavsum muddatlari turlari."""

    TEAM_REGISTRATION = "team_registration", _("Team Registration")
    JUDGE_REGISTRATION = "judge_registration", _("Judge Registration")
    CASE_RELEASE = "case_release", _("Case Release")
    CLARIFICATION_QUESTIONS = "clarification_questions", _("Clarification Questions")
    CLARIFICATIONS_RELEASE = "clarifications_release", _("Clarifications Release")
    CLAIMANT_MEMORANDUM = "claimant_memorandum", _("Claimant Memorandum")
    RESPONDENT_MEMORANDUM = "respondent_memorandum", _("Respondent Memorandum")
    WRITTEN_EVALUATION = "written_evaluation", _("Written Evaluation")
    ORAL_ROUNDS = "oral_rounds", _("Oral Rounds")
    APPEALS = "appeals", _("Appeals")
    RESULTS_PUBLICATION = "results_publication", _("Results Publication")


class SeasonDeadline(BaseModel):
    """TZ FR-SEA-003: mavsumga bog'liq muddat (deadline).

    `description` is rendered on the PUBLIC `/calendar/` page, so it is stored
    per language and read back through `TranslatedText`. `type` needs no such
    treatment — `DeadlineType` labels are already `gettext_lazy` strings.
    """

    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="deadlines")
    type = models.CharField(_("type"), max_length=30, choices=DeadlineType.choices)
    starts_at = models.DateTimeField(_("starts at"), null=True, blank=True)
    ends_at = models.DateTimeField(_("ends at"))
    is_hard_deadline = models.BooleanField(_("hard deadline"), default=True)
    description_uz = models.TextField(_("Description (Uzbek)"), blank=True)
    description_ru = models.TextField(_("Description (Russian)"), blank=True)
    description_en = models.TextField(_("Description (English)"), blank=True)

    description = TranslatedText("description")

    class Meta:
        unique_together = ("season", "type")
        ordering = ["ends_at"]

    def __str__(self) -> str:
        return f"{self.season} — {self.get_type_display()}"


def default_tie_break_config() -> list[str]:
    """TZ FR-RES-005: standart tie-break zanjiri tartibi."""
    return ["oral", "written", "wins", "judges_decision", "admin_decision"]


def default_late_penalty_config() -> dict[str, int]:
    """TZ BR-PEN-001..004: standart kechikish jarimasi sozlamalari."""
    return {"first_hour_points": 1, "per_hour_points": 2, "max_hours": 24}


class SeasonScoringConfig(BaseModel):
    """TZ §10.18-19, FR-RES-001..005: mavsumga xos bal hisoblash sozlamalari."""

    season = models.OneToOneField(Season, on_delete=models.CASCADE, related_name="scoring_config")
    written_weight = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("30"))
    oral_weight = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("70"))
    written_max_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("30"))
    oral_max_score = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("75"))
    decimal_step = models.DecimalField(max_digits=3, decimal_places=2, default=Decimal("0.5"))
    tie_break_config = models.JSONField(default=default_tie_break_config)
    late_penalty_config = models.JSONField(default=default_late_penalty_config)

    def __str__(self) -> str:
        return f"Scoring config — {self.season}"

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.email import EMAIL_MAX_LENGTH
from apps.common.models import BaseModel
from apps.common.storages import private_storage
from apps.common.validators import document_validator
from apps.competitions.models import Season
from apps.institutions.models import Institution


class TeamStatus(models.TextChoices):
    """TZ FR-TEAM-007: jamoa arizasi holatlari."""

    DRAFT = "draft", _("Draft")
    SUBMITTED = "submitted", _("Submitted")
    UNDER_REVIEW = "under_review", _("Under Review")
    NEEDS_CORRECTION = "needs_correction", _("Needs Correction")
    APPROVED = "approved", _("Approved")
    REJECTED = "rejected", _("Rejected")
    WITHDRAWN = "withdrawn", _("Withdrawn")
    DISQUALIFIED = "disqualified", _("Disqualified")


class Team(BaseModel):
    """TZ §12.4: jamoa arizasi va profili."""

    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="teams")
    institution = models.ForeignKey(
        Institution, null=True, blank=True, on_delete=models.SET_NULL, related_name="teams"
    )
    name = models.CharField(_("team name"), max_length=255)
    representative_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="teams"
    )
    # TZ §12.4. IXTIYORIY: vakilning `User.email` i baribir majburiy va
    # noyob, ya'ni jamoa hech qachon bog'lanib bo'lmaydigan bo'lmaydi.
    contact_email = models.EmailField(_("contact email"), max_length=EMAIL_MAX_LENGTH, blank=True)
    status = models.CharField(max_length=30, choices=TeamStatus.choices, default=TeamStatus.DRAFT)
    anonymous_code = models.CharField(max_length=20, blank=True, default="")
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_teams",
    )
    rejection_reason = models.TextField(blank=True)
    admin_comment = models.TextField(blank=True)
    written_stage_disqualified = models.BooleanField(default=False)
    consent_confirmed = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # Bitta mas'ul vakil — bitta mavsumda bitta jamoa (TZ §6.2)
            models.UniqueConstraint(
                fields=["season", "representative_user"], name="uniq_representative_per_season"
            ),
            # Shifr mavsum ichida takrorlanmaydi (FR-TEAM-010)
            models.UniqueConstraint(
                fields=["season", "anonymous_code"],
                name="uniq_anonymous_code_per_season",
                condition=~models.Q(anonymous_code=""),
            ),
        ]

    def __str__(self) -> str:
        """XAVFSIZLIK (TZ §18.3): standart ko'rinish — SHIFR, nom emas.

        Shablonda tasodifiy `{{ team }}` yozilsa ham hakamga jamoa nomi chiqmaydi.
        Haqiqiy nom kerak bo'lganda (admin sahifalari) `team.name` aniq yoziladi.
        """
        return self.anonymous_code or f"Team {str(self.pk)[:8]}"


class StudyLevel(models.TextChoices):
    BACHELOR = "bachelor", _("Bachelor")
    MASTER = "master", _("Master")
    OTHER = "other", _("Other")


class TeamMember(BaseModel):
    """TZ FR-TEAM-004: jamoa a'zosi (talaba). Hujjatlar — maxfiy storage'da."""

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="members")
    first_name = models.CharField(_("first name"), max_length=150)
    last_name = models.CharField(_("last name"), max_length=150)
    middle_name = models.CharField(_("middle name"), max_length=150, blank=True)
    birth_date = models.DateField(_("date of birth"), null=True, blank=True)
    # FR-TEAM-005 ("bir talaba — bir jamoa") AYNAN shu maydon bo'yicha
    # tekshiriladi (`apps/teams/services.py`), shuning uchun majburiy.
    #
    # DB CheckConstraint ATAYLAB yo'q: bu maydon login identifikatori emas,
    # cheklov esa django-admin'da `Foo@Bar.uz` yozgan administratorga
    # IntegrityError 500 berardi. Solishtirish so'rovda `Lower()` bilan
    # ketadi, forma esa `NormalizedEmailField` orqali kichik harfda yozadi.
    email = models.EmailField(_("email"), max_length=EMAIL_MAX_LENGTH)
    study_level = models.CharField(
        _("study level"), max_length=20, choices=StudyLevel.choices, default=StudyLevel.BACHELOR
    )
    course = models.PositiveSmallIntegerField(_("course"), null=True, blank=True)
    student_document = models.FileField(
        _("student document"),
        storage=private_storage,
        upload_to="team_documents/%Y/",
        null=True,
        blank=True,
        validators=[document_validator],
    )
    translated_document = models.FileField(
        _("translated document"),
        storage=private_storage,
        upload_to="team_documents/%Y/",
        null=True,
        blank=True,
        validators=[document_validator],
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["last_name", "first_name"]

    def __str__(self) -> str:
        return f"{self.last_name} {self.first_name}"


class Coach(BaseModel):
    """TZ FR-TEAM-003 (Nizom ustun): jamoaga ko'pi bilan 1 murabbiy — OneToOne."""

    team = models.OneToOneField(Team, on_delete=models.CASCADE, related_name="coach")
    first_name = models.CharField(_("first name"), max_length=150)
    last_name = models.CharField(_("last name"), max_length=150)
    position = models.CharField(_("position"), max_length=255, blank=True)
    institution = models.CharField(_("institution"), max_length=255, blank=True)
    email = models.EmailField(_("email"), max_length=EMAIL_MAX_LENGTH, blank=True)

    class Meta:
        verbose_name_plural = _("coaches")

    def __str__(self) -> str:
        return f"{self.last_name} {self.first_name}"


class ChangeRequestStatus(models.TextChoices):
    SUBMITTED = "submitted", _("Submitted")
    APPROVED = "approved", _("Approved")
    REJECTED = "rejected", _("Rejected")


class TeamChangeRequest(BaseModel):
    """TZ FR-TEAM-009: tasdiqdan keyingi tarkib o'zgarishi so'rovi."""

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="change_requests")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    description = models.TextField(_("description"))
    document = models.FileField(
        _("document"),
        storage=private_storage,
        upload_to="change_requests/%Y/",
        null=True,
        blank=True,
        validators=[document_validator],
    )
    status = models.CharField(
        max_length=20, choices=ChangeRequestStatus.choices, default=ChangeRequestStatus.SUBMITTED
    )
    admin_comment = models.TextField(blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="decided_change_requests",
    )
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Change request — {self.team}"

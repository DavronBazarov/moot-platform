from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.models import BaseModel
from apps.common.storages import private_storage
from apps.common.validators import document_validator
from apps.competitions.models import Season
from apps.institutions.models import Institution
from apps.teams.models import Team


class JudgeStatus(models.TextChoices):
    """TZ FR-JUD-002: hakam arizasi holatlari."""

    DRAFT = "draft", _("Draft")
    SUBMITTED = "submitted", _("Submitted")
    UNDER_REVIEW = "under_review", _("Under Review")
    APPROVED = "approved", _("Approved")
    REJECTED = "rejected", _("Rejected")
    SUSPENDED = "suspended", _("Suspended")


class JudgeProfile(BaseModel):
    """TZ §12.5: hakam profili. User bilan OneToOne."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="judge_profile"
    )
    # D4: hakamning manzili — `judge.user.email`. Bu yerda ikkinchi nusxa
    # saqlanmaydi, aks holda ikki qiymat vaqt o'tib ajralib ketardi.
    organization = models.CharField(_("organization"), max_length=255, blank=True)
    position = models.CharField(_("position"), max_length=255, blank=True)
    country = models.CharField(_("country"), max_length=100, blank=True)
    years_of_experience = models.PositiveSmallIntegerField(
        _("years of experience"), null=True, blank=True
    )
    biography = models.TextField(_("biography"), blank=True)
    languages = models.CharField(_("languages"), max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=JudgeStatus.choices, default=JudgeStatus.DRAFT)
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_judges",
    )
    rejection_reason = models.TextField(blank=True)
    # FR-JUD-003: yuklama limitlari (admin belgilaydi)
    max_written_assignments = models.PositiveSmallIntegerField(default=4)
    max_oral_rounds = models.PositiveSmallIntegerField(default=4)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Judge {self.user}"


class ExpertiseArea(models.TextChoices):
    DIGITAL_LAW = "digital_law", _("Digital / IT Law")
    INTERNATIONAL_LAW = "international_law", _("International Law")
    ARBITRATION = "arbitration", _("Arbitration")
    DATA_PROTECTION = "data_protection", _("Data Protection & Privacy")
    IP_LAW = "ip_law", _("Intellectual Property")
    COMMERCIAL_LAW = "commercial_law", _("Commercial Law")
    OTHER = "other", _("Other")


class JudgeExpertise(BaseModel):
    judge = models.ForeignKey(JudgeProfile, on_delete=models.CASCADE, related_name="expertises")
    area = models.CharField(_("expertise area"), max_length=30, choices=ExpertiseArea.choices)
    note = models.CharField(_("note"), max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["judge", "area"], name="uniq_judge_expertise")
        ]
        verbose_name_plural = _("judge expertises")

    def __str__(self) -> str:
        return f"{self.judge} — {self.get_area_display()}"


class JudgeDocument(BaseModel):
    """Tasdiqlovchi hujjatlar — maxfiy storage'da (TZ §18.4)."""

    class DocumentType(models.TextChoices):
        CV = "cv", _("CV / Resume")
        DIPLOMA = "diploma", _("Diploma")
        CERTIFICATE = "certificate", _("Certificate")
        OTHER = "other", _("Other")

    class VerificationStatus(models.TextChoices):
        PENDING = "pending", _("Pending")
        VERIFIED = "verified", _("Verified")
        REJECTED = "rejected", _("Rejected")

    judge = models.ForeignKey(JudgeProfile, on_delete=models.CASCADE, related_name="documents")
    document_type = models.CharField(
        _("document type"), max_length=20, choices=DocumentType.choices, default=DocumentType.CV
    )
    file = models.FileField(
        _("file"),
        storage=private_storage,
        upload_to="judge_documents/%Y/",
        validators=[document_validator],
    )
    verification_status = models.CharField(
        max_length=20, choices=VerificationStatus.choices, default=VerificationStatus.PENDING
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.judge} — {self.get_document_type_display()}"


class JudgeAvailability(BaseModel):
    """FR-JUD-003: hakam mavjud bo'lgan vaqt oralig'i."""

    judge = models.ForeignKey(JudgeProfile, on_delete=models.CASCADE, related_name="availability")
    start_at = models.DateTimeField(_("starts at"))
    end_at = models.DateTimeField(_("ends at"))
    available = models.BooleanField(_("available"), default=True)
    note = models.CharField(_("note"), max_length=255, blank=True)

    class Meta:
        ordering = ["start_at"]
        verbose_name_plural = _("judge availability")

    def __str__(self) -> str:
        return f"{self.judge} {self.start_at:%Y-%m-%d %H:%M}–{self.end_at:%H:%M}"


class DeclarationType(models.TextChoices):
    SEASON = "season", _("Season-wide")
    TEAM = "team", _("Specific Team")
    INSTITUTION = "institution", _("Specific Institution")


class ConflictDeclaration(BaseModel):
    """TZ FR-JUD-004: manfaatlar to'qnashuvi deklaratsiyasi."""

    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="conflicts")
    judge = models.ForeignKey(JudgeProfile, on_delete=models.CASCADE, related_name="conflicts")
    team = models.ForeignKey(
        Team, null=True, blank=True, on_delete=models.CASCADE, related_name="conflicts"
    )
    institution = models.ForeignKey(
        Institution, null=True, blank=True, on_delete=models.CASCADE, related_name="conflicts"
    )
    declaration_type = models.CharField(
        _("declaration type"),
        max_length=20,
        choices=DeclarationType.choices,
        default=DeclarationType.SEASON,
    )
    has_conflict = models.BooleanField(_("conflict of interest exists"), default=False)
    details = models.TextField(_("details"), blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Conflict declaration — {self.judge}"

    def clean(self) -> None:
        """Hech kimni nomlamagan deklaratsiya hech kimni himoya qilmaydi.

        `has_conflict_with_team()` mosligini `team` yoki `institution` ustuni
        bo'yicha qidiradi, ya'ni ikkalasi ham bo'sh yozuv taqsimlash
        algoritmiga umuman ko'rinmaydi. Forma esa aynan shunday yozuvni qabul
        qilar edi: "Muayyan jamoa" tanlanadi, jamoa bo'sh qoldiriladi,
        saqlanadi — hakam to'qnashuvni e'lon qildim deb o'ylaydi, tizim uni
        baribir o'sha jamoaga biriktiradi.
        """
        super().clean()
        errors: dict[str, str] = {}
        if self.declaration_type == DeclarationType.TEAM:
            if self.team_id is None:
                errors["team"] = _("Choose the team this declaration is about.")
            if self.institution_id is not None:
                errors["institution"] = _("Leave this empty for a team declaration.")
        elif self.declaration_type == DeclarationType.INSTITUTION:
            if self.institution_id is None:
                errors["institution"] = _("Choose the institution this declaration is about.")
            if self.team_id is not None:
                errors["team"] = _("Leave this empty for an institution declaration.")
        elif self.declaration_type == DeclarationType.SEASON:
            # Mavsum bo'yicha e'lon "men hech kim bilan bog'liq emasman" degani.
            # Unga to'qnashuv belgisi qo'yilsa, u hech nimani to'xtatmaydi —
            # shuning uchun jimgina qabul qilinmaydi.
            if self.has_conflict:
                errors["has_conflict"] = _(
                    "A season-wide declaration cannot carry a conflict. "
                    "Name the team or the institution instead."
                )
            if self.team_id is not None:
                errors["team"] = _("Leave this empty for a season-wide declaration.")
            if self.institution_id is not None:
                errors["institution"] = _("Leave this empty for a season-wide declaration.")
        if errors:
            raise ValidationError(errors)

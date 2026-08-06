from django.conf import settings
from django.db import models

from apps.common.models import BaseModel
from apps.common.storages import private_storage
from apps.common.validators import document_validator
from apps.competitions.models import Season
from apps.institutions.models import Institution
from apps.teams.models import Team


class JudgeStatus(models.TextChoices):
    """TZ FR-JUD-002: hakam arizasi holatlari."""

    DRAFT = "draft", "Draft"
    SUBMITTED = "submitted", "Submitted"
    UNDER_REVIEW = "under_review", "Under Review"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
    SUSPENDED = "suspended", "Suspended"


class JudgeProfile(BaseModel):
    """TZ §12.5: hakam profili. User bilan OneToOne."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="judge_profile"
    )
    phone = models.CharField(max_length=50, blank=True)
    organization = models.CharField(max_length=255, blank=True)
    position = models.CharField(max_length=255, blank=True)
    country = models.CharField(max_length=100, blank=True)
    years_of_experience = models.PositiveSmallIntegerField(null=True, blank=True)
    biography = models.TextField(blank=True)
    languages = models.CharField(max_length=255, blank=True)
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
        return f"Judge {self.user.email}"


class ExpertiseArea(models.TextChoices):
    DIGITAL_LAW = "digital_law", "Digital / IT Law"
    INTERNATIONAL_LAW = "international_law", "International Law"
    ARBITRATION = "arbitration", "Arbitration"
    DATA_PROTECTION = "data_protection", "Data Protection & Privacy"
    IP_LAW = "ip_law", "Intellectual Property"
    COMMERCIAL_LAW = "commercial_law", "Commercial Law"
    OTHER = "other", "Other"


class JudgeExpertise(BaseModel):
    judge = models.ForeignKey(JudgeProfile, on_delete=models.CASCADE, related_name="expertises")
    area = models.CharField(max_length=30, choices=ExpertiseArea.choices)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["judge", "area"], name="uniq_judge_expertise")
        ]
        verbose_name_plural = "judge expertises"

    def __str__(self) -> str:
        return f"{self.judge} — {self.get_area_display()}"


class JudgeDocument(BaseModel):
    """Tasdiqlovchi hujjatlar — maxfiy storage'da (TZ §18.4)."""

    class DocumentType(models.TextChoices):
        CV = "cv", "CV / Resume"
        DIPLOMA = "diploma", "Diploma"
        CERTIFICATE = "certificate", "Certificate"
        OTHER = "other", "Other"

    class VerificationStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"

    judge = models.ForeignKey(JudgeProfile, on_delete=models.CASCADE, related_name="documents")
    document_type = models.CharField(
        max_length=20, choices=DocumentType.choices, default=DocumentType.CV
    )
    file = models.FileField(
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
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    available = models.BooleanField(default=True)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["start_at"]
        verbose_name_plural = "judge availability"

    def __str__(self) -> str:
        return f"{self.judge} {self.start_at:%Y-%m-%d %H:%M}–{self.end_at:%H:%M}"


class DeclarationType(models.TextChoices):
    SEASON = "season", "Season-wide"
    TEAM = "team", "Specific Team"
    INSTITUTION = "institution", "Specific Institution"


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
        max_length=20, choices=DeclarationType.choices, default=DeclarationType.SEASON
    )
    has_conflict = models.BooleanField(default=False)
    details = models.TextField(blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Conflict declaration — {self.judge}"

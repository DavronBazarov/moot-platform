from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.models import BaseModel
from apps.common.validators import public_document_validator
from apps.competitions.models import Season


class DocumentType(models.TextChoices):
    """TZ FR-PUB-002: rasmiy hujjat turlari."""

    REGULATION = "regulation", _("Regulation")
    COMPETITION_RULES = "competition_rules", _("Competition Rules")
    EVALUATION_CRITERIA = "evaluation_criteria", _("Evaluation Criteria")
    CALENDAR = "calendar", _("Calendar Plan")
    OTHER = "other", _("Other")


class OfficialDocument(BaseModel):
    season = models.ForeignKey(
        Season, null=True, blank=True, on_delete=models.SET_NULL, related_name="documents"
    )
    title = models.CharField(max_length=255)
    type = models.CharField(max_length=30, choices=DocumentType.choices, default=DocumentType.OTHER)
    description = models.TextField(blank=True)
    version = models.CharField(max_length=50, blank=True)
    file = models.FileField(upload_to="documents/%Y/", validators=[public_document_validator])
    published_at = models.DateTimeField(null=True, blank=True)
    is_public = models.BooleanField(default=True)

    class Meta:
        ordering = ["-published_at"]

    def __str__(self) -> str:
        return self.title


class NewsStatus(models.TextChoices):
    DRAFT = "draft", _("Draft")
    SCHEDULED = "scheduled", _("Scheduled")
    PUBLISHED = "published", _("Published")
    ARCHIVED = "archived", _("Archived")


class NewsPost(BaseModel):
    """TZ FR-PUB-003: yangiliklar, rejalashtirilgan e'lon bilan."""

    season = models.ForeignKey(
        Season, null=True, blank=True, on_delete=models.SET_NULL, related_name="news"
    )
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    excerpt = models.TextField(blank=True)
    body = models.TextField()
    cover_image = models.ImageField(upload_to="news/%Y/", null=True, blank=True)
    status = models.CharField(max_length=20, choices=NewsStatus.choices, default=NewsStatus.DRAFT)
    published_at = models.DateTimeField(null=True, blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )

    class Meta:
        ordering = ["-published_at", "-created_at"]

    def __str__(self) -> str:
        return self.title


class MediaType(models.TextChoices):
    PHOTO = "photo", _("Photo")
    VIDEO = "video", _("Video")
    STREAM = "stream", _("Live Stream")
    PRESS = "press", _("Press Release")


class MediaItem(BaseModel):
    """TZ FR-PUB-004: media galereya elementi (fayl yoki tashqi havola)."""

    season = models.ForeignKey(
        Season, null=True, blank=True, on_delete=models.SET_NULL, related_name="media_items"
    )
    type = models.CharField(max_length=20, choices=MediaType.choices, default=MediaType.PHOTO)
    title = models.CharField(max_length=255)
    file = models.FileField(
        upload_to="media_items/%Y/",
        null=True,
        blank=True,
        validators=[public_document_validator],
    )
    external_url = models.URLField(blank=True)
    thumbnail = models.ImageField(upload_to="media_items/thumbs/%Y/", null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]

    def __str__(self) -> str:
        return self.title


class SponsorLevel(models.TextChoices):
    GENERAL = "general", _("General Partner")
    GOLD = "gold", _("Gold")
    SILVER = "silver", _("Silver")
    PARTNER = "partner", _("Partner")


class Sponsor(BaseModel):
    """TZ FR-PUB-005: homiy/hamkor."""

    season = models.ForeignKey(
        Season, null=True, blank=True, on_delete=models.SET_NULL, related_name="sponsors"
    )
    name = models.CharField(max_length=255)
    logo = models.ImageField(upload_to="sponsors/")
    website = models.URLField(blank=True)
    description = models.TextField(blank=True)
    level = models.CharField(
        max_length=20, choices=SponsorLevel.choices, default=SponsorLevel.PARTNER
    )
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "name"]

    def __str__(self) -> str:
        return self.name


class OpportunityCategory(models.TextChoices):
    GRANT = "grant", _("Grant")
    SCHOLARSHIP = "scholarship", _("Scholarship")
    INTERNSHIP = "internship", _("Internship")
    PRACTICE = "practice", _("Practice Program")
    EXCHANGE = "exchange", _("Exchange Program")
    EDUCATION = "education", _("Special Education")
    PARTNER_OFFER = "partner_offer", _("Partner Offer")


class Opportunity(BaseModel):
    """TZ FR-PUB-006: g'oliblarga beriladigan imkoniyatlar — faqat axborot sahifasi."""

    season = models.ForeignKey(
        Season, null=True, blank=True, on_delete=models.SET_NULL, related_name="opportunities"
    )
    title = models.CharField(max_length=255)
    category = models.CharField(
        max_length=30, choices=OpportunityCategory.choices, default=OpportunityCategory.GRANT
    )
    provider = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    eligibility = models.TextField(blank=True)
    related_award = models.CharField(max_length=255, blank=True)
    deadline = models.DateField(null=True, blank=True)
    external_url = models.URLField(blank=True)
    file = models.FileField(
        upload_to="opportunities/",
        null=True,
        blank=True,
        validators=[public_document_validator],
    )
    is_active = models.BooleanField(default=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]
        verbose_name_plural = _("opportunities")

    def __str__(self) -> str:
        return self.title

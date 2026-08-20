from django.conf import settings
from django.core.cache import cache
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.i18n_fields import TranslatedText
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
        Season,
        verbose_name=_("season"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="documents",
    )
    title_uz = models.CharField(_("Title (Uzbek)"), max_length=255)
    title_ru = models.CharField(_("Title (Russian)"), max_length=255, blank=True)
    title_en = models.CharField(_("Title (English)"), max_length=255, blank=True)
    type = models.CharField(
        _("type"), max_length=30, choices=DocumentType.choices, default=DocumentType.OTHER
    )
    description_uz = models.TextField(_("Description (Uzbek)"), blank=True)
    description_ru = models.TextField(_("Description (Russian)"), blank=True)
    description_en = models.TextField(_("Description (English)"), blank=True)
    version = models.CharField(_("version"), max_length=50, blank=True)
    file = models.FileField(
        _("file"), upload_to="documents/%Y/", validators=[public_document_validator]
    )
    published_at = models.DateTimeField(_("published at"), null=True, blank=True)
    is_public = models.BooleanField(_("public"), default=True)

    title = TranslatedText("title")
    description = TranslatedText("description")

    class Meta:
        ordering = ["-published_at"]

    def __str__(self) -> str:
        return self.title


class NewsStatus(models.TextChoices):
    DRAFT = "draft", _("Draft")
    SCHEDULED = "scheduled", _("Scheduled")
    PUBLISHED = "published", _("published")
    ARCHIVED = "archived", _("Archived")


class NewsPost(BaseModel):
    """TZ FR-PUB-003: yangiliklar, rejalashtirilgan e'lon bilan."""

    season = models.ForeignKey(
        Season,
        verbose_name=_("season"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="news",
    )
    title_uz = models.CharField(_("Title (Uzbek)"), max_length=255)
    title_ru = models.CharField(_("Title (Russian)"), max_length=255, blank=True)
    title_en = models.CharField(_("Title (English)"), max_length=255, blank=True)
    slug = models.SlugField(_("slug"), max_length=255, unique=True)
    excerpt_uz = models.TextField(_("Excerpt (Uzbek)"), blank=True)
    excerpt_ru = models.TextField(_("Excerpt (Russian)"), blank=True)
    excerpt_en = models.TextField(_("Excerpt (English)"), blank=True)
    body_uz = models.TextField(_("Body (Uzbek)"))
    body_ru = models.TextField(_("Body (Russian)"), blank=True)
    body_en = models.TextField(_("Body (English)"), blank=True)
    cover_image = models.ImageField(_("cover image"), upload_to="news/%Y/", null=True, blank=True)
    status = models.CharField(
        _("status"), max_length=20, choices=NewsStatus.choices, default=NewsStatus.DRAFT
    )
    published_at = models.DateTimeField(_("published at"), null=True, blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )

    title = TranslatedText("title")
    excerpt = TranslatedText("excerpt")
    body = TranslatedText("body")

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
        Season,
        verbose_name=_("season"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="media_items",
    )
    type = models.CharField(
        _("type"), max_length=20, choices=MediaType.choices, default=MediaType.PHOTO
    )
    title_uz = models.CharField(_("Title (Uzbek)"), max_length=255)
    title_ru = models.CharField(_("Title (Russian)"), max_length=255, blank=True)
    title_en = models.CharField(_("Title (English)"), max_length=255, blank=True)
    file = models.FileField(
        _("file"),
        upload_to="media_items/%Y/",
        null=True,
        blank=True,
        validators=[public_document_validator],
    )
    external_url = models.URLField(_("external link"), blank=True)
    thumbnail = models.ImageField(
        _("thumbnail"), upload_to="media_items/thumbs/%Y/", null=True, blank=True
    )
    published_at = models.DateTimeField(_("published at"), null=True, blank=True)

    title = TranslatedText("title")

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
        Season,
        verbose_name=_("season"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="sponsors",
    )
    name = models.CharField(_("name"), max_length=255)
    logo = models.ImageField(_("logo"), upload_to="sponsors/")
    website = models.URLField(_("website"), blank=True)
    description_uz = models.TextField(_("Description (Uzbek)"), blank=True)
    description_ru = models.TextField(_("Description (Russian)"), blank=True)
    description_en = models.TextField(_("Description (English)"), blank=True)
    level = models.CharField(
        _("level"), max_length=20, choices=SponsorLevel.choices, default=SponsorLevel.PARTNER
    )
    display_order = models.PositiveIntegerField(_("display order"), default=0)
    is_active = models.BooleanField(_("active"), default=True)

    description = TranslatedText("description")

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
        Season,
        verbose_name=_("season"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="opportunities",
    )
    title_uz = models.CharField(_("Title (Uzbek)"), max_length=255)
    title_ru = models.CharField(_("Title (Russian)"), max_length=255, blank=True)
    title_en = models.CharField(_("Title (English)"), max_length=255, blank=True)
    category = models.CharField(
        _("category"),
        max_length=30,
        choices=OpportunityCategory.choices,
        default=OpportunityCategory.GRANT,
    )
    provider_uz = models.CharField(_("Provider (Uzbek)"), max_length=255, blank=True)
    provider_ru = models.CharField(_("Provider (Russian)"), max_length=255, blank=True)
    provider_en = models.CharField(_("Provider (English)"), max_length=255, blank=True)
    description_uz = models.TextField(_("Description (Uzbek)"), blank=True)
    description_ru = models.TextField(_("Description (Russian)"), blank=True)
    description_en = models.TextField(_("Description (English)"), blank=True)
    eligibility_uz = models.TextField(_("Eligibility (Uzbek)"), blank=True)
    eligibility_ru = models.TextField(_("Eligibility (Russian)"), blank=True)
    eligibility_en = models.TextField(_("Eligibility (English)"), blank=True)
    related_award_uz = models.CharField(_("Related award (Uzbek)"), max_length=255, blank=True)
    related_award_ru = models.CharField(_("Related award (Russian)"), max_length=255, blank=True)
    related_award_en = models.CharField(_("Related award (English)"), max_length=255, blank=True)
    deadline = models.DateField(_("deadline"), null=True, blank=True)
    external_url = models.URLField(_("external link"), blank=True)
    file = models.FileField(
        _("file"),
        upload_to="opportunities/",
        null=True,
        blank=True,
        validators=[public_document_validator],
    )
    is_active = models.BooleanField(_("active"), default=True)
    published_at = models.DateTimeField(_("published at"), null=True, blank=True)

    title = TranslatedText("title")
    provider = TranslatedText("provider")
    description = TranslatedText("description")
    eligibility = TranslatedText("eligibility")
    related_award = TranslatedText("related_award")

    class Meta:
        ordering = ["-published_at", "-created_at"]
        verbose_name_plural = _("opportunities")

    def __str__(self) -> str:
        return self.title


class SitePageSlug(models.TextChoices):
    """Tahrirlanadigan statik sahifalar ro'yxati — kodda qat'iy belgilangan.

    Admin yangi sahifa qo'sha olmaydi va mavjudini o'chira olmaydi, faqat
    matnini tahrirlaydi. Shu sabab shablondagi `{% url %}` hech qachon
    yo'q sahifaga ishora qilmaydi.
    """

    ABOUT = "about", _("About the Competition")
    CONTACT = "contact", _("Contact")
    FAQ = "faq", _("Frequently Asked Questions")
    HOME_HERO = "home-hero", _("Home page hero")


class SitePage(BaseModel):
    """Administrator tahrirlaydigan statik sahifa matni.

    Matn markdown ko'rinishida saqlanadi va shablonda `|markdown` filtri bilan
    chiqariladi — filtr `nh3` allowlist'idan o'tkazadi (`apps.common.templatetags.ui`).
    """

    slug = models.SlugField(_("Page"), max_length=50, unique=True, choices=SitePageSlug.choices)
    title_uz = models.CharField(_("Title (Uzbek)"), max_length=255)
    title_ru = models.CharField(_("Title (Russian)"), max_length=255, blank=True)
    title_en = models.CharField(_("Title (English)"), max_length=255, blank=True)
    body_uz = models.TextField(_("Body (Uzbek)"))
    body_ru = models.TextField(_("Body (Russian)"), blank=True)
    body_en = models.TextField(_("Body (English)"), blank=True)
    is_published = models.BooleanField(_("published"), default=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Updated by"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )

    title = TranslatedText("title")
    body = TranslatedText("body")

    class Meta:
        ordering = ["slug"]
        verbose_name = _("site page")
        verbose_name_plural = _("site pages")

    def __str__(self) -> str:
        return self.title or self.slug


class FaqItem(BaseModel):
    """Ko'p so'raladigan savol — javob markdown ko'rinishida saqlanadi."""

    question_uz = models.CharField(_("Question (Uzbek)"), max_length=500)
    question_ru = models.CharField(_("Question (Russian)"), max_length=500, blank=True)
    question_en = models.CharField(_("Question (English)"), max_length=500, blank=True)
    answer_uz = models.TextField(_("Answer (Uzbek)"))
    answer_ru = models.TextField(_("Answer (Russian)"), blank=True)
    answer_en = models.TextField(_("Answer (English)"), blank=True)
    display_order = models.PositiveIntegerField(_("display order"), default=0)
    is_active = models.BooleanField(_("active"), default=True)

    question = TranslatedText("question")
    answer = TranslatedText("answer")

    class Meta:
        ordering = ["display_order", "created_at"]
        verbose_name = _("FAQ item")
        verbose_name_plural = _("FAQ items")

    def __str__(self) -> str:
        return self.question


class SiteSetting(BaseModel):
    """Sayt bo'ylab yagona yozuv: tashkilotchi nomi va aloqa ma'lumotlari.

    Har bir sahifaning altbilimi shu yozuvni o'qiydi, shuning uchun `load()`
    natijasi keshlanadi — aks holda har so'rovga bitta ortiqcha SELECT tushardi.
    Yozuv umuman bo'lmasa saqlanmagan bo'sh nusxa qaytadi: sayt hech qachon
    "sozlamalar yaratilmagan" degani uchun 500 bermaydi.
    """

    CACHE_KEY = "content:site_setting"
    CACHE_TTL = 300

    organizer_name_uz = models.CharField(_("Organizer name (Uzbek)"), max_length=255)
    organizer_name_ru = models.CharField(_("Organizer name (Russian)"), max_length=255, blank=True)
    organizer_name_en = models.CharField(_("Organizer name (English)"), max_length=255, blank=True)
    address_uz = models.CharField(_("Address (Uzbek)"), max_length=255, blank=True)
    address_ru = models.CharField(_("Address (Russian)"), max_length=255, blank=True)
    address_en = models.CharField(_("Address (English)"), max_length=255, blank=True)
    contact_email = models.EmailField(_("Contact email"), blank=True)
    contact_phone = models.CharField(_("Contact phone"), max_length=50, blank=True)
    telegram_url = models.URLField(_("Telegram"), blank=True)
    facebook_url = models.URLField(_("Facebook"), blank=True)
    instagram_url = models.URLField(_("Instagram"), blank=True)
    youtube_url = models.URLField(_("YouTube"), blank=True)

    organizer_name = TranslatedText("organizer_name")
    address = TranslatedText("address")

    class Meta:
        verbose_name = _("site settings")
        verbose_name_plural = _("site settings")

    def __str__(self) -> str:
        return self.organizer_name or str(_("Site settings"))

    @classmethod
    def load(cls) -> "SiteSetting":
        """Yagona yozuv (keshdan). Yozuv yo'q bo'lsa — saqlanmagan bo'sh nusxa."""
        cached = cache.get(cls.CACHE_KEY)
        if cached is not None:
            return cached
        instance = cls.objects.order_by("created_at").first() or cls()
        cache.set(cls.CACHE_KEY, instance, cls.CACHE_TTL)
        return instance

    @classmethod
    def clear_cache(cls) -> None:
        cache.delete(cls.CACHE_KEY)

    def save(self, *args, **kwargs):
        """Ikkinchi yozuv yaratilishini to'sadi — jadval har doim bir qatorli.

        Boshqa yozuv mavjud bo'lsa, yangi qator qo'shish o'rniga o'shaning `pk`
        siga yoziladi: shu tariqa "sozlamalar ikkitaga bo'linib ketdi, footer
        qaysi birini ko'rsatyapti?" degan holat umuman yuzaga kelmaydi.
        """
        existing = type(self).objects.exclude(pk=self.pk).order_by("created_at").first()
        if existing is not None:
            self.pk = existing.pk
            # `auto_now_add` faqat INSERT'da ishlaydi — bu yerda UPDATE bo'ladi,
            # shuning uchun yaratilgan vaqti mavjud qatordan ko'chiriladi.
            self.created_at = existing.created_at
            self._state.adding = False
            kwargs.pop("force_insert", None)
        super().save(*args, **kwargs)
        self.clear_cache()

    def delete(self, *args, **kwargs):
        result = super().delete(*args, **kwargs)
        self.clear_cache()
        return result

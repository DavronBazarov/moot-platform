from django.contrib import admin

from apps.common.i18n_fields import translated_search_fields
from apps.content.models import (
    FaqItem,
    MediaItem,
    NewsPost,
    OfficialDocument,
    Opportunity,
    SitePage,
    SiteSetting,
    Sponsor,
)


@admin.register(OfficialDocument)
class OfficialDocumentAdmin(admin.ModelAdmin):
    list_display = ["title", "type", "season", "version", "is_public", "published_at"]
    list_filter = ["type", "is_public", "season"]
    search_fields = translated_search_fields("title", "description")
    ordering = ["-published_at"]


@admin.register(NewsPost)
class NewsPostAdmin(admin.ModelAdmin):
    list_display = ["title", "status", "season", "published_at", "author"]
    list_filter = ["status", "season"]
    search_fields = translated_search_fields("title", "excerpt", "body")
    prepopulated_fields = {"slug": ("title_uz",)}
    ordering = ["-published_at", "-created_at"]


@admin.register(MediaItem)
class MediaItemAdmin(admin.ModelAdmin):
    list_display = ["title", "type", "season", "published_at"]
    list_filter = ["type", "season"]
    search_fields = translated_search_fields("title")
    ordering = ["-published_at", "-created_at"]


@admin.register(Sponsor)
class SponsorAdmin(admin.ModelAdmin):
    list_display = ["name", "level", "season", "display_order", "is_active"]
    list_filter = ["level", "is_active", "season"]
    search_fields = ["name"]
    ordering = ["display_order", "name"]


@admin.register(Opportunity)
class OpportunityAdmin(admin.ModelAdmin):
    list_display = ["title", "category", "provider", "deadline", "is_active", "season"]
    list_filter = ["category", "is_active", "season"]
    search_fields = translated_search_fields("title", "provider", "description")
    ordering = ["-published_at", "-created_at"]


@admin.register(SitePage)
class SitePageAdmin(admin.ModelAdmin):
    """Faqat tahrirlash: to'rtta sahifa `SitePageSlug` bilan qat'iy belgilangan,
    qo'shish/o'chirish shablonlardagi `{% url %}` ni buzardi."""

    list_display = ["slug", "title", "is_published", "updated_at", "updated_by"]
    list_filter = ["is_published"]
    search_fields = translated_search_fields("title", "body")
    ordering = ["slug"]

    def has_add_permission(self, request) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


@admin.register(FaqItem)
class FaqItemAdmin(admin.ModelAdmin):
    list_display = ["question", "display_order", "is_active"]
    list_filter = ["is_active"]
    search_fields = translated_search_fields("question", "answer")
    ordering = ["display_order", "created_at"]


@admin.register(SiteSetting)
class SiteSettingAdmin(admin.ModelAdmin):
    """Yagona yozuv — ikkinchisini qo'shishga ruxsat yo'q (`SiteSetting.save()`
    ham buni to'sadi, bu esa tugmani ko'rsatmaydi)."""

    list_display = ["organizer_name", "contact_email", "contact_phone", "updated_at"]
    search_fields = translated_search_fields("organizer_name", "address")

    def has_add_permission(self, request) -> bool:
        return not SiteSetting.objects.exists()

    def has_delete_permission(self, request, obj=None) -> bool:
        return False

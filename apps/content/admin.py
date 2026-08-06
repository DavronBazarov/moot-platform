from django.contrib import admin

from apps.content.models import MediaItem, NewsPost, OfficialDocument, Opportunity, Sponsor


@admin.register(OfficialDocument)
class OfficialDocumentAdmin(admin.ModelAdmin):
    list_display = ["title", "type", "season", "version", "is_public", "published_at"]
    list_filter = ["type", "is_public", "season"]
    search_fields = ["title", "description"]
    ordering = ["-published_at"]


@admin.register(NewsPost)
class NewsPostAdmin(admin.ModelAdmin):
    list_display = ["title", "status", "season", "published_at", "author"]
    list_filter = ["status", "season"]
    search_fields = ["title", "excerpt", "body"]
    prepopulated_fields = {"slug": ("title",)}
    ordering = ["-published_at", "-created_at"]


@admin.register(MediaItem)
class MediaItemAdmin(admin.ModelAdmin):
    list_display = ["title", "type", "season", "published_at"]
    list_filter = ["type", "season"]
    search_fields = ["title"]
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
    search_fields = ["title", "provider", "description"]
    ordering = ["-published_at", "-created_at"]

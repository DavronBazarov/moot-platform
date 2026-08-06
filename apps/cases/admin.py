from django.contrib import admin

from apps.cases.models import CaseFile, Clarification, ClarificationBatch, ClarificationQuestion


@admin.register(CaseFile)
class CaseFileAdmin(admin.ModelAdmin):
    list_display = ("title", "season", "version", "is_final", "published_at")
    list_filter = ("season", "is_final")
    search_fields = ("title",)


@admin.register(ClarificationQuestion)
class ClarificationQuestionAdmin(admin.ModelAdmin):
    list_display = ("team", "season", "status", "submitted_at")
    list_filter = ("season", "status")
    search_fields = ("question",)


@admin.register(ClarificationBatch)
class ClarificationBatchAdmin(admin.ModelAdmin):
    list_display = ("title", "season", "status", "published_at")
    list_filter = ("season", "status")
    search_fields = ("title",)


@admin.register(Clarification)
class ClarificationAdmin(admin.ModelAdmin):
    list_display = ("season", "batch", "display_order", "published_at")
    list_filter = ("season", "batch")

"""Read-mostly django-admin registrations for judges (TZ FR-JUD-001..004).

Status, workload and document-verification changes should go through
`apps.judges.services` / `apps.judges.management_views` (audit trail +
transition validation), not through raw admin edits — `status` and the
workload fields are left editable here only as an emergency fallback, same
as other apps in this codebase (see apps/teams/admin.py).
"""

from django.contrib import admin

from apps.judges.models import (
    ConflictDeclaration,
    JudgeAvailability,
    JudgeDocument,
    JudgeExpertise,
    JudgeProfile,
)


class JudgeExpertiseInline(admin.TabularInline):
    model = JudgeExpertise
    extra = 0


class JudgeDocumentInline(admin.TabularInline):
    model = JudgeDocument
    extra = 0
    readonly_fields = ["verification_status"]
    exclude = ["file"]  # maxfiy storage — admin formasida ko'rsatilmaydi (§18.4)


@admin.register(JudgeProfile)
class JudgeProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "status", "organization", "country", "submitted_at", "approved_at"]
    list_filter = ["status", "country"]
    search_fields = [
        "user__first_name",
        "user__last_name",
        "user__phone",
        "organization",
        "country",
    ]
    readonly_fields = ["submitted_at", "approved_at", "approved_by"]
    inlines = [JudgeExpertiseInline, JudgeDocumentInline]


@admin.register(JudgeExpertise)
class JudgeExpertiseAdmin(admin.ModelAdmin):
    list_display = ["judge", "area", "note"]
    list_filter = ["area"]
    search_fields = ["judge__user__phone"]


@admin.register(JudgeDocument)
class JudgeDocumentAdmin(admin.ModelAdmin):
    exclude = ["file"]
    list_display = ["judge", "document_type", "verification_status", "created_at"]
    list_filter = ["document_type", "verification_status"]
    search_fields = ["judge__user__phone"]


@admin.register(JudgeAvailability)
class JudgeAvailabilityAdmin(admin.ModelAdmin):
    list_display = ["judge", "start_at", "end_at", "available"]
    list_filter = ["available"]
    search_fields = ["judge__user__phone"]


@admin.register(ConflictDeclaration)
class ConflictDeclarationAdmin(admin.ModelAdmin):
    list_display = ["judge", "season", "declaration_type", "has_conflict", "confirmed_at"]
    list_filter = ["declaration_type", "has_conflict", "season"]
    search_fields = ["judge__user__phone"]
    readonly_fields = ["confirmed_at"]

"""Read-mostly django-admin registrations for teams (TZ FR-TEAM-001..010).

`anonymous_code` is read-only here — it must only ever be changed through
`apps.teams.services.override_anonymous_code` (audit trail + validation), not
through a raw admin edit.
"""

from django.contrib import admin

from apps.teams.models import Coach, Team, TeamChangeRequest, TeamMember


class TeamMemberInline(admin.TabularInline):
    model = TeamMember
    extra = 0
    # Maxfiy fayllar admin formasida ko'rsatilmaydi: private_storage.url() xato beradi
    # va uni "tuzatish" ochiq URL ochib qo'yish xavfini tug'diradi (§18.4).
    exclude = ["student_document", "translated_document"]


class CoachInline(admin.StackedInline):
    model = Coach
    extra = 0
    max_num = 1


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ["name", "season", "institution", "status", "anonymous_code", "submitted_at"]
    list_filter = ["season", "status"]
    search_fields = ["name", "contact_email", "anonymous_code", "institution__name"]
    readonly_fields = ["anonymous_code"]
    inlines = [TeamMemberInline, CoachInline]


@admin.register(TeamMember)
class TeamMemberAdmin(admin.ModelAdmin):
    exclude = ["student_document", "translated_document"]
    list_display = ["last_name", "first_name", "team", "email", "study_level", "is_active"]
    list_filter = ["study_level", "is_active"]
    search_fields = ["first_name", "last_name", "email", "team__name"]


@admin.register(Coach)
class CoachAdmin(admin.ModelAdmin):
    list_display = ["last_name", "first_name", "team", "email"]
    search_fields = ["first_name", "last_name", "email", "team__name"]


@admin.register(TeamChangeRequest)
class TeamChangeRequestAdmin(admin.ModelAdmin):
    exclude = ["document"]
    list_display = ["team", "status", "requested_by", "created_at", "decided_at"]
    list_filter = ["status"]
    search_fields = ["team__name"]
    readonly_fields = ["requested_by", "created_at"]

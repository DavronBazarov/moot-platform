"""Read-mostly django-admin registrations for appeals (TZ FR-APL-001..005).

`Appeal.status`/`decision`/`decided_by`/`decided_at` must only ever change
through `apps.appeals.services.set_appeal_status` (state-machine validation +
audit trail + team notification), and `Penalty` rows are only ever created
through `apps.appeals.services.apply_penalty` / deactivated through
`deactivate_penalty` — never through a raw admin edit, mirroring
`apps.memorandums.admin`/`apps.oral_rounds.admin`'s process-owned-field
pattern. `AppealEvidence.file` lives on `private_storage`, whose `.url()`
deliberately raises (TZ §18.4, no open `/media/` URL); it is excluded from
the inline for the same reason `apps.memorandums.admin` excludes its private
file fields.
"""

from django.contrib import admin

from apps.appeals.models import Appeal, AppealEvidence, Penalty


class AppealEvidenceInline(admin.TabularInline):
    model = AppealEvidence
    extra = 0
    fields = ["file_name", "description"]
    readonly_fields = ["file_name"]

    @admin.display(description="File")
    def file_name(self, obj: AppealEvidence) -> str:
        return obj.file.name.rsplit("/", 1)[-1] if obj and obj.file else "—"


@admin.register(Appeal)
class AppealAdmin(admin.ModelAdmin):
    list_display = ["team", "season", "status", "submitted_at", "decided_at"]
    list_filter = ["season", "status"]
    search_fields = ["team__name", "team__anonymous_code", "description"]
    readonly_fields = ["status", "decision", "decided_by", "decided_at", "submitted_at"]
    inlines = [AppealEvidenceInline]


@admin.register(Penalty)
class PenaltyAdmin(admin.ModelAdmin):
    list_display = ["team", "season", "type", "points", "is_active", "applied_by", "created_at"]
    list_filter = ["season", "type", "is_active"]
    search_fields = ["team__name", "team__anonymous_code", "reason"]
    readonly_fields = ["team", "season", "type", "points", "reason", "is_active", "applied_by"]

    def has_add_permission(self, request) -> bool:
        # Penalties are only ever created through `services.apply_penalty`
        # (season/team consistency, audit log, team notification).
        return False

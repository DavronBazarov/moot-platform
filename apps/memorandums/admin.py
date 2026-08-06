"""Read-mostly django-admin registrations for memorandums (TZ FR-MEM-001..009).

Status, penalty, late-exception and anonymity fields are read-only here —
they must only ever change through `apps.memorandums.services` (audit trail
+ validation), never through a raw admin edit.

`pdf_file`/`editable_file`/`declaration_file` are excluded from every admin
form: they live on `private_storage`, whose `.url()` deliberately raises
(TZ §18.4, no open `/media/` URL) — the admin's default file widget calls
`.url()` to render a download link and would crash. Use the permission-
checked `memorandum_files:version-file` view (management UI) instead.
"""

from django.contrib import admin

from apps.memorandums.models import AIDeclaration, Memorandum, MemorandumVersion


@admin.register(Memorandum)
class MemorandumAdmin(admin.ModelAdmin):
    list_display = [
        "team",
        "side",
        "status",
        "submitted_at",
        "late_minutes",
        "penalty_points",
        "penalty_overridden",
        "anonymity_status",
    ]
    list_filter = ["season", "side", "status", "anonymity_status"]
    search_fields = ["team__name", "team__anonymous_code"]
    readonly_fields = [
        "status",
        "submitted_at",
        "late_minutes",
        "penalty_points",
        "penalty_overridden",
        "anonymity_status",
        "late_exception_granted",
        "late_exception_reason",
        "active_version",
    ]


@admin.register(MemorandumVersion)
class MemorandumVersionAdmin(admin.ModelAdmin):
    list_display = [
        "memorandum",
        "version_number",
        "malware_scan_status",
        "is_active",
        "uploaded_by",
        "uploaded_at",
    ]
    list_filter = ["malware_scan_status", "is_active"]
    search_fields = ["memorandum__team__name", "memorandum__team__anonymous_code"]
    exclude = ["pdf_file", "editable_file"]
    readonly_fields = [
        "memorandum",
        "version_number",
        "original_pdf_name",
        "original_editable_name",
        "pdf_size",
        "editable_size",
        "pdf_checksum",
        "editable_checksum",
        "malware_scan_status",
        "metadata_check_result",
        "uploaded_by",
        "upload_started_at",
        "uploaded_at",
        "is_active",
    ]

    def has_add_permission(self, request) -> bool:
        # Versions are only ever created through `services.upload_version`
        # (version numbering, checksums, scan scheduling); no raw admin adds.
        return False


@admin.register(AIDeclaration)
class AIDeclarationAdmin(admin.ModelAdmin):
    list_display = ["memorandum", "used_ai", "confirmed_by", "confirmed_at"]
    list_filter = ["used_ai"]
    search_fields = ["memorandum__team__name", "memorandum__team__anonymous_code"]
    exclude = ["declaration_file"]
    readonly_fields = ["declaration_file_name"]

    @admin.display(description="Declaration file")
    def declaration_file_name(self, obj: AIDeclaration) -> str:
        return obj.declaration_file.name.rsplit("/", 1)[-1] if obj.declaration_file else "—"

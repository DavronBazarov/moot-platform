"""Read-mostly django-admin registrations for certificates (TZ FR-CER-001..005).

`Certificate` is entirely produced by `apps.certificates.services`
(serial numbering, QR, PDF render, revoke) — no raw admin adds, and every
field stays read-only, mirroring `apps.oral_rounds.admin`'s process-owned-
model pattern. `pdf_file` lives on `private_storage`, whose `.url()`
deliberately raises (TZ §18.4, no open `/media/` URL); it is excluded from
the admin form for the same reason `apps.memorandums.admin` excludes its
private file fields — download via the permission-checked, code-gated
`certificates:download` view instead (FR-CER-004; public, not admin-only,
since anyone holding the verification code/serial may confirm authenticity).
`CertificateTemplate` has no service (plain CRUD via the management UI, like
`RoundStage`/`Venue` in `apps.oral_rounds.admin`) and stays fully editable.
"""

from django.contrib import admin

from apps.certificates.models import Certificate, CertificateTemplate


@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display = [
        "serial_number",
        "recipient_name",
        "recipient_type",
        "season",
        "issued_at",
        "is_valid",
    ]
    list_filter = ["season", "recipient_type"]
    search_fields = ["serial_number", "recipient_name", "verification_code"]
    exclude = ["pdf_file"]
    readonly_fields = [
        "season",
        "recipient_type",
        "recipient_name",
        "recipient_email",
        "recipient_reference",
        "team_or_institution",
        "award_title",
        "serial_number",
        "verification_code",
        "issued_at",
        "issued_by",
        "revoked_at",
        "revoke_reason",
    ]

    def has_add_permission(self, request) -> bool:
        return False


@admin.register(CertificateTemplate)
class CertificateTemplateAdmin(admin.ModelAdmin):
    list_display = ["name", "type", "season", "is_active"]
    list_filter = ["type", "is_active", "season"]
    search_fields = ["name"]

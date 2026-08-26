"""Django admin registration for `Notification` — read-only.

Notifications are system-written records (created by
`apps.notifications.services`, never hand-authored), so creating/editing them
through django-admin is disabled; deletion stays available for routine
cleanup (unlike `AuditLog`, which TZ FR-AUD-003 requires to be fully
immutable).
"""

from django.contrib import admin

from apps.notifications.models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["user", "type", "title", "is_read", "created_at"]
    list_filter = ["type", "read_at"]
    search_fields = ["user__email", "title", "message"]
    readonly_fields = [f.name for f in Notification._meta.fields]

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

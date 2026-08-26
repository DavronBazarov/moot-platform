"""Django admin registration for `Notification` and `EmailLog` — read-only.

Both are system-written records (created by `apps.notifications.services`
and `apps.notifications.email`, never hand-authored), so creating/editing
them through django-admin is disabled. Notification deletion stays available
for routine cleanup; `EmailLog` has its own retention job
(`apps.notifications.tasks.purge_email_logs`) so it does not need one either
(unlike `AuditLog`, which TZ FR-AUD-003 requires to be fully immutable).

The primary way administrators read `EmailLog` is the dedicated viewer at
`/management/emails/` (`apps.notifications.management_views`) — this
django-admin registration is a secondary, read-only mirror.
"""

from django.contrib import admin

from apps.notifications.models import EmailLog, Notification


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


@admin.register(EmailLog)
class EmailLogAdmin(admin.ModelAdmin):
    list_display = ["recipient", "subject", "status", "attempts", "sent_at"]
    list_filter = ["status", "template"]
    search_fields = ["recipient", "subject"]
    readonly_fields = [f.name for f in EmailLog._meta.fields]

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

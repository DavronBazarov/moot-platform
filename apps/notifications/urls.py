"""User-facing notification routes (TZ FR-NOT-002).

Wired into `config/urls.py`. The admin-facing email log is a separate
include — `apps.notifications.management_urls` (`notifications_mgmt`).
"""

from django.urls import path

from apps.notifications.views import MarkAllReadView, MarkReadView, NotificationListView

app_name = "notifications"

urlpatterns = [
    path("notifications/", NotificationListView.as_view(), name="list"),
    path("notifications/mark-all-read/", MarkAllReadView.as_view(), name="mark-all-read"),
    path("notifications/<uuid:pk>/read/", MarkReadView.as_view(), name="mark-read"),
]

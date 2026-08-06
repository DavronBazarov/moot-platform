"""User-facing notification routes (TZ FR-NOT-002).

Not yet wired into `config/urls.py` (integration step, out of this task's
file ownership) — mirrors `apps/content/urls.py` and friends. Integration
step should add:
    path("", include("apps.notifications.urls"))
    path("", include("apps.notifications.management_urls"))
"""

from django.urls import path

from apps.notifications.views import MarkAllReadView, MarkReadView, NotificationListView

app_name = "notifications"

urlpatterns = [
    path("notifications/", NotificationListView.as_view(), name="list"),
    path("notifications/mark-all-read/", MarkAllReadView.as_view(), name="mark-all-read"),
    path("notifications/<uuid:pk>/read/", MarkReadView.as_view(), name="mark-read"),
]

"""Admin-facing routes for the `EmailLog` viewer (TZ §12.13, §23).

New file — apps/notifications/urls.py (user-facing notification cabinet) is
owned by the same task but left as its own include; see the docstring there.
Not yet wired into config/urls.py (out of this task's file ownership);
integration step should add:
    path("", include("apps.notifications.management_urls"))
"""

from django.urls import path

from apps.notifications.management_views import EmailLogListView, EmailLogRetryView

app_name = "notifications_mgmt"

urlpatterns = [
    path("management/emails/", EmailLogListView.as_view(), name="emails_list"),
    path("management/emails/<uuid:pk>/retry/", EmailLogRetryView.as_view(), name="emails_retry"),
]

"""Admin-facing routes for the `EmailLog` viewer (TZ §12.13, §23).

`apps/notifications/urls.py` (the user-facing notification cabinet) is a
separate include; see the docstring there. Wired into `config/urls.py`
alongside the other `management_urls` includes.
"""

from django.urls import path

from apps.notifications.management_views import EmailLogListView, EmailLogRetryView

app_name = "notifications_mgmt"

urlpatterns = [
    path("management/emails/", EmailLogListView.as_view(), name="emails-list"),
    path(
        "management/emails/<uuid:pk>/retry/",
        EmailLogRetryView.as_view(),
        name="email-retry",
    ),
]

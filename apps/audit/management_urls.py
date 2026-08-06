"""Admin-facing routes for the read-only `AuditLog` viewer (TZ FR-AUD).

New file — apps/audit/urls.py is a separate (currently empty) stub not
touched here. Not yet wired into config/urls.py (out of this task's file
ownership); integration step should add:
    path("", include("apps.audit.management_urls"))
"""

from django.urls import path

from apps.audit.management_views import AuditLogDetailView, AuditLogListView

app_name = "audit_mgmt"

urlpatterns = [
    path("management/audit/", AuditLogListView.as_view(), name="list"),
    path("management/audit/<uuid:pk>/", AuditLogDetailView.as_view(), name="detail"),
]

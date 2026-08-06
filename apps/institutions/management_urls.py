"""Admin-facing routes for the institution directory & dedup merge (TZ §12.3).

New file — apps/institutions/urls.py (public routes) is owned by another agent
and is left untouched (currently empty). Not yet wired into config/urls.py
(out of this task's file ownership); integration step should add:
    path("", include("apps.institutions.management_urls"))
"""

from django.urls import path

from apps.institutions.management_views import InstitutionListView, InstitutionMergeView

app_name = "institutions_mgmt"

urlpatterns = [
    path("management/institutions/", InstitutionListView.as_view(), name="list"),
    path("management/institutions/merge/", InstitutionMergeView.as_view(), name="merge"),
]

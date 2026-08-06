"""Admin-facing routes for appeal/penalty review (TZ FR-APL-003..005).

New file — apps/appeals/{models,services,forms,views,urls}.py (team-facing)
are owned by another agent and are left untouched. Not yet wired into
config/urls.py (out of this task's file ownership); integration step should
add: path("", include("apps.appeals.management_urls"))
"""

from django.urls import path

from apps.appeals.management_views import (
    AppealDetailView,
    AppealListView,
    AppealPenaltyCreateView,
    AppealStatusChangeView,
    EvidenceDownloadView,
    PenaltyDeactivateView,
)

app_name = "appeals_mgmt"

urlpatterns = [
    path("management/appeals/", AppealListView.as_view(), name="list"),
    path("management/appeals/<uuid:pk>/", AppealDetailView.as_view(), name="detail"),
    path(
        "management/appeals/<uuid:pk>/status/",
        AppealStatusChangeView.as_view(),
        name="status",
    ),
    path(
        "management/appeals/<uuid:pk>/penalty/",
        AppealPenaltyCreateView.as_view(),
        name="penalty-add",
    ),
    path(
        "management/appeals/penalties/<uuid:pk>/deactivate/",
        PenaltyDeactivateView.as_view(),
        name="penalty-deactivate",
    ),
    path(
        "management/appeals/evidence/<uuid:pk>/download/",
        EvidenceDownloadView.as_view(),
        name="evidence-download",
    ),
]

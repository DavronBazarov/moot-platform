"""Admin-facing routes for the results dashboard + awards (TZ FR-RES-001..007).

New file — apps/results/{models,services,views,urls,selectors}.py (public +
team-facing) are owned by another agent and are left untouched. Not yet
wired into config/urls.py (out of this task's file ownership); integration
step should add: path("", include("apps.results.management_urls"))
"""

from django.urls import path

from apps.results.management_views import (
    AwardCreateView,
    AwardDeleteView,
    AwardUpdateView,
    CalculateResultsView,
    ResultsDashboardView,
    ResultsStatusAdvanceView,
)

app_name = "results_mgmt"

urlpatterns = [
    path("management/results/", ResultsDashboardView.as_view(), name="dashboard"),
    path("management/results/calculate/", CalculateResultsView.as_view(), name="calculate"),
    path("management/results/advance/", ResultsStatusAdvanceView.as_view(), name="advance"),
    path("management/results/awards/add/", AwardCreateView.as_view(), name="award-add"),
    path("management/results/awards/<uuid:pk>/edit/", AwardUpdateView.as_view(), name="award-edit"),
    path(
        "management/results/awards/<uuid:pk>/delete/",
        AwardDeleteView.as_view(),
        name="award-delete",
    ),
]

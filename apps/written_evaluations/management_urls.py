"""Admin-facing routes for assignment/monitoring (TZ FR-ASG-002..004,
FR-WEV-004..006, PLAN task 62).

New file — apps/written_evaluations/{models,services,views,urls,forms,
selectors,file_urls,file_views,tasks}.py are owned by other agents and are
left untouched. Not yet wired into config/urls.py (out of this task's file
ownership); integration step should add:
    path("", include("apps.written_evaluations.management_urls"))
"""

from django.urls import path

from apps.written_evaluations.management_views import (
    AssignJudgesView,
    AssignmentDetailView,
    AssignmentListView,
    ReassignView,
    ReopenEvaluationView,
    ScoresOverviewView,
)

app_name = "wev_mgmt"

urlpatterns = [
    path("management/written-evaluations/", AssignmentListView.as_view(), name="list"),
    path("management/written-evaluations/assign/", AssignJudgesView.as_view(), name="assign"),
    path("management/written-evaluations/scores/", ScoresOverviewView.as_view(), name="scores"),
    path(
        "management/written-evaluations/assignments/<uuid:pk>/",
        AssignmentDetailView.as_view(),
        name="assignment",
    ),
    path(
        "management/written-evaluations/assignments/<uuid:pk>/reassign/",
        ReassignView.as_view(),
        name="reassign",
    ),
    path(
        "management/written-evaluations/evaluations/<uuid:pk>/reopen/",
        ReopenEvaluationView.as_view(),
        name="reopen",
    ),
]

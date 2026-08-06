"""Admin-facing routes for judge application review (TZ FR-JUD-002..004, §12.5).

New file — apps/judges/urls.py (public routes, currently empty) and
apps/judges/file_urls.py are owned by another agent and are left untouched.
Not yet wired into config/urls.py (out of this task's file ownership);
integration step should add:
    path("", include("apps.judges.management_urls"))
"""

from django.urls import path

from apps.judges.management_views import (
    ApproveJudgeView,
    ConflictsOverviewView,
    DocumentDecideView,
    JudgeDetailView,
    JudgeListView,
    ReinstateJudgeView,
    RejectJudgeView,
    SetWorkloadView,
    StartReviewView,
    SuspendJudgeView,
)

app_name = "judges_mgmt"

urlpatterns = [
    path("management/judges/", JudgeListView.as_view(), name="list"),
    path("management/judges/conflicts/", ConflictsOverviewView.as_view(), name="conflicts"),
    path(
        "management/judges/documents/<uuid:pk>/decide/",
        DocumentDecideView.as_view(),
        name="document-decide",
    ),
    path("management/judges/<uuid:pk>/", JudgeDetailView.as_view(), name="detail"),
    path(
        "management/judges/<uuid:pk>/start-review/",
        StartReviewView.as_view(),
        name="start-review",
    ),
    path("management/judges/<uuid:pk>/approve/", ApproveJudgeView.as_view(), name="approve"),
    path("management/judges/<uuid:pk>/reject/", RejectJudgeView.as_view(), name="reject"),
    path("management/judges/<uuid:pk>/suspend/", SuspendJudgeView.as_view(), name="suspend"),
    path(
        "management/judges/<uuid:pk>/reinstate/",
        ReinstateJudgeView.as_view(),
        name="reinstate",
    ),
    path("management/judges/<uuid:pk>/workload/", SetWorkloadView.as_view(), name="workload"),
]

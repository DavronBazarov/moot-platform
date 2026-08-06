"""Admin-facing routes for team application review (TZ FR-TEAM-007..010, §12.3).

New file — apps/teams/urls.py (public routes) is owned by another agent and is
left untouched. Not yet wired into config/urls.py (out of this task's file
ownership); integration step should add:
    path("", include("apps.teams.management_urls"))
"""

from django.urls import path

from apps.teams.management_views import (
    ApproveTeamView,
    ChangeRequestDecideView,
    DisqualifyTeamView,
    OverrideCodeView,
    RejectTeamView,
    ReturnForCorrectionView,
    StartReviewView,
    TeamDetailView,
    TeamListView,
    WithdrawTeamView,
)

app_name = "teams_mgmt"

urlpatterns = [
    path("management/teams/", TeamListView.as_view(), name="list"),
    path("management/teams/<uuid:pk>/", TeamDetailView.as_view(), name="detail"),
    path(
        "management/teams/<uuid:pk>/start-review/",
        StartReviewView.as_view(),
        name="start-review",
    ),
    path("management/teams/<uuid:pk>/approve/", ApproveTeamView.as_view(), name="approve"),
    path(
        "management/teams/<uuid:pk>/needs-correction/",
        ReturnForCorrectionView.as_view(),
        name="needs-correction",
    ),
    path("management/teams/<uuid:pk>/reject/", RejectTeamView.as_view(), name="reject"),
    path(
        "management/teams/<uuid:pk>/disqualify/",
        DisqualifyTeamView.as_view(),
        name="disqualify",
    ),
    path("management/teams/<uuid:pk>/withdraw/", WithdrawTeamView.as_view(), name="withdraw"),
    path("management/teams/<uuid:pk>/code/", OverrideCodeView.as_view(), name="override-code"),
    path(
        "management/teams/change-requests/<uuid:pk>/decide/",
        ChangeRequestDecideView.as_view(),
        name="cr-decide",
    ),
]

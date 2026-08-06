"""Admin-facing routes for oral-rounds management (TZ FR-RND-001..006,
FR-OEV-003,004).

New file — apps/oral_rounds/{models,services,views,urls,selectors}.py and
templates/oral_rounds/ (participant side) are owned by another agent and are
left untouched. Not yet wired into config/urls.py (out of this task's file
ownership); integration step should add:
    path("", include("apps.oral_rounds.management_urls"))
"""

from django.urls import path

from apps.oral_rounds.management_views import (
    RoundAssignJudgesView,
    RoundCreateTimersView,
    RoundCreateView,
    RoundDetailView,
    RoundFinalizeView,
    RoundJudgeRemoveView,
    RoundListView,
    RoundOperatorLinkView,
    RoundScheduleView,
    StageCreateView,
    StageGenerateRandomView,
    StageGenerateSeedView,
    StageListView,
    StageUpdateView,
    VenueCreateView,
    VenueListView,
    VenueUpdateView,
)

app_name = "rounds_mgmt"

urlpatterns = [
    # Stages (FR-RND-001)
    path("management/rounds/", StageListView.as_view(), name="stages"),
    path("management/rounds/stages/add/", StageCreateView.as_view(), name="stage-add"),
    path("management/rounds/stages/<uuid:pk>/edit/", StageUpdateView.as_view(), name="stage-edit"),
    path(
        "management/rounds/stages/<uuid:pk>/generate/random/",
        StageGenerateRandomView.as_view(),
        name="stage-generate-random",
    ),
    path(
        "management/rounds/stages/<uuid:pk>/generate/seed/",
        StageGenerateSeedView.as_view(),
        name="stage-generate-seed",
    ),
    # Rounds (FR-RND-004)
    path("management/rounds/rounds/", RoundListView.as_view(), name="rounds"),
    path("management/rounds/rounds/add/", RoundCreateView.as_view(), name="round-add"),
    path("management/rounds/rounds/<uuid:pk>/", RoundDetailView.as_view(), name="round"),
    path(
        "management/rounds/rounds/<uuid:pk>/schedule/",
        RoundScheduleView.as_view(),
        name="round-schedule",
    ),
    path(
        "management/rounds/rounds/<uuid:pk>/assign-judges/",
        RoundAssignJudgesView.as_view(),
        name="round-assign-judges",
    ),
    path(
        "management/rounds/judges/<uuid:pk>/remove/",
        RoundJudgeRemoveView.as_view(),
        name="round-judge-remove",
    ),
    path(
        "management/rounds/rounds/<uuid:pk>/timers/create/",
        RoundCreateTimersView.as_view(),
        name="round-create-timers",
    ),
    path(
        "management/rounds/rounds/<uuid:pk>/operator-link/",
        RoundOperatorLinkView.as_view(),
        name="round-operator-link",
    ),
    path(
        "management/rounds/rounds/<uuid:pk>/finalize/",
        RoundFinalizeView.as_view(),
        name="round-finalize",
    ),
    # Venues (FR-RND-005)
    path("management/rounds/venues/", VenueListView.as_view(), name="venues"),
    path("management/rounds/venues/add/", VenueCreateView.as_view(), name="venue-add"),
    path("management/rounds/venues/<uuid:pk>/edit/", VenueUpdateView.as_view(), name="venue-edit"),
]

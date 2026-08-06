from django.urls import path

from apps.competitions.views import (
    ArchiveSeasonView,
    DeadlineCreateView,
    DeadlineUpdateView,
    SeasonCreateView,
    SeasonDetailView,
    SeasonListView,
    SeasonUpdateView,
)

app_name = "competitions"

urlpatterns = [
    path("management/seasons/", SeasonListView.as_view(), name="season_list"),
    path("management/seasons/create/", SeasonCreateView.as_view(), name="season_create"),
    path("management/seasons/<uuid:pk>/", SeasonDetailView.as_view(), name="season_detail"),
    path("management/seasons/<uuid:pk>/edit/", SeasonUpdateView.as_view(), name="season_edit"),
    path(
        "management/seasons/<uuid:pk>/archive/",
        ArchiveSeasonView.as_view(),
        name="season_archive",
    ),
    path(
        "management/seasons/<uuid:season_pk>/deadlines/add/",
        DeadlineCreateView.as_view(),
        name="deadline_create",
    ),
    path(
        "management/seasons/deadlines/<uuid:pk>/edit/",
        DeadlineUpdateView.as_view(),
        name="deadline_edit",
    ),
]

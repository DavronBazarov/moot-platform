"""Admin-facing routes for memorandum monitoring (TZ FR-MEM-005..009, BR-PEN-002, §23).

New file — apps/memorandums/{models,services,forms,views,urls,file_urls,
file_views,tasks}.py are owned by another agent and are left untouched. Not
yet wired into config/urls.py (out of this task's file ownership);
integration step should add:
    path("", include("apps.memorandums.management_urls"))
"""

from django.urls import path

from apps.memorandums.management_views import (
    AnonymityStatusView,
    DeadlineExtensionView,
    LateExceptionView,
    MemorandumDetailView,
    MemorandumListView,
    PenaltyOverrideView,
)

app_name = "memorandums_mgmt"

urlpatterns = [
    path("management/memorandums/", MemorandumListView.as_view(), name="list"),
    path(
        "management/memorandums/deadline-extension/",
        DeadlineExtensionView.as_view(),
        name="deadline-extension",
    ),
    path(
        "management/memorandums/<uuid:pk>/",
        MemorandumDetailView.as_view(),
        name="detail",
    ),
    path(
        "management/memorandums/<uuid:pk>/penalty/",
        PenaltyOverrideView.as_view(),
        name="penalty",
    ),
    path(
        "management/memorandums/<uuid:pk>/exception/",
        LateExceptionView.as_view(),
        name="exception",
    ),
    path(
        "management/memorandums/<uuid:pk>/anonymity/",
        AnonymityStatusView.as_view(),
        name="anonymity",
    ),
]

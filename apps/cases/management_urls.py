"""Admin-facing routes for case/fabula & clarifications management (TZ FR-CLA-001..005).

New file — apps/cases/urls.py (public routes, currently empty) is owned by
another agent and is left untouched. Not yet wired into config/urls.py (out of
this task's file ownership); integration step should add:
    path("", include("apps.cases.management_urls"))
"""

from django.urls import path

from apps.cases.management_views import (
    BatchCreateView,
    BatchDetailView,
    BatchListView,
    BatchPublishView,
    CaseFileCreateView,
    CaseFileListView,
    CaseFilePublishView,
    CaseFileUpdateView,
    ClarificationAddView,
    ClarificationRemoveView,
    QuestionListView,
    QuestionStatusView,
)

app_name = "cases_mgmt"

urlpatterns = [
    # Case files / fabula
    path("management/cases/", CaseFileListView.as_view(), name="list"),
    path("management/cases/add/", CaseFileCreateView.as_view(), name="add"),
    path("management/cases/<uuid:pk>/edit/", CaseFileUpdateView.as_view(), name="edit"),
    path("management/cases/<uuid:pk>/publish/", CaseFilePublishView.as_view(), name="publish"),
    # Clarification questions
    path("management/cases/questions/", QuestionListView.as_view(), name="questions"),
    path(
        "management/cases/questions/<uuid:pk>/status/",
        QuestionStatusView.as_view(),
        name="question-status",
    ),
    # Clarification batches (composer)
    path("management/cases/batches/", BatchListView.as_view(), name="batches"),
    path("management/cases/batches/add/", BatchCreateView.as_view(), name="batch-add"),
    path("management/cases/batches/<uuid:pk>/", BatchDetailView.as_view(), name="batch-detail"),
    path(
        "management/cases/batches/<uuid:pk>/clarifications/add/",
        ClarificationAddView.as_view(),
        name="clarification-add",
    ),
    path(
        "management/cases/batches/clarifications/<uuid:pk>/remove/",
        ClarificationRemoveView.as_view(),
        name="clarification-remove",
    ),
    path(
        "management/cases/batches/<uuid:pk>/publish/",
        BatchPublishView.as_view(),
        name="batch-publish",
    ),
]

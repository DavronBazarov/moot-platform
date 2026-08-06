"""Team-facing memorandum UI routes (TZ FR-MEM-001..008, §15.2).

Not yet wired into `config/urls.py` — that file is outside this app's ownership.
Whoever owns `config/` should add `path("", include("apps.memorandums.urls"))`
(see `apps.memorandums.file_urls`, which is already wired in the same way).
"""

from django.urls import path

from apps.memorandums import views

app_name = "memorandums"

urlpatterns = [
    path("team/memorandums/", views.MemorandumOverview.as_view(), name="overview"),
    path("team/memorandums/<str:side>/upload/", views.UploadView.as_view(), name="upload"),
    path(
        "team/memorandums/<str:side>/versions/",
        views.VersionsListView.as_view(),
        name="versions",
    ),
    path(
        "team/memorandums/<str:side>/ai-declaration/",
        views.AIDeclarationView.as_view(),
        name="ai-declaration",
    ),
]

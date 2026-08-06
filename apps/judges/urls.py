"""Judge-facing cabinet UI routes (TZ §15.3).

Not yet wired into `config/urls.py` — that file is outside this app's ownership.
Whoever owns `config/` should add `path("", include("apps.judges.urls"))` (see
`apps.judges.file_urls`, which is already wired in the same way).
"""

from django.urls import path

from apps.judges import views

app_name = "judges"

urlpatterns = [
    path("register/judge/", views.JudgeSignupView.as_view(), name="signup"),
    path("judge/", views.DashboardView.as_view(), name="dashboard"),
    path("judge/profile/", views.ProfileView.as_view(), name="profile"),
    path("judge/expertise/", views.ExpertiseView.as_view(), name="expertise"),
    path(
        "judge/expertise/<uuid:pk>/delete/",
        views.ExpertiseDeleteView.as_view(),
        name="expertise-delete",
    ),
    path("judge/documents/", views.DocumentsView.as_view(), name="documents"),
    path(
        "judge/documents/<uuid:pk>/delete/",
        views.DocumentDeleteView.as_view(),
        name="document-delete",
    ),
    path("judge/availability/", views.AvailabilityView.as_view(), name="availability"),
    path(
        "judge/availability/<uuid:pk>/delete/",
        views.AvailabilityDeleteView.as_view(),
        name="availability-delete",
    ),
    path("judge/submit/", views.SubmitView.as_view(), name="submit"),
    path("judge/conflicts/", views.ConflictsView.as_view(), name="conflicts"),
    path(
        "judge/conflicts/<uuid:pk>/confirm/",
        views.ConflictConfirmView.as_view(),
        name="conflict-confirm",
    ),
]

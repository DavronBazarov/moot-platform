"""Team-facing registration UI routes (TZ §15.2).

Not yet wired into `config/urls.py` — that file is outside this app's ownership.
Whoever owns `config/` should add `path("", include("apps.teams.urls"))` (see
`apps.teams.file_urls`, which is already wired in the same way).
"""

from django.urls import path

from apps.teams import views

app_name = "teams"

urlpatterns = [
    path("register/team/", views.RepresentativeSignupView.as_view(), name="signup"),
    path("team/", views.TeamDashboardView.as_view(), name="dashboard"),
    path("team/apply/", views.TeamCreateView.as_view(), name="apply"),
    path("team/edit/", views.TeamUpdateView.as_view(), name="edit"),
    path("team/members/", views.MembersListView.as_view(), name="members"),
    path("team/members/add/", views.MemberCreateView.as_view(), name="member-add"),
    path("team/members/<uuid:pk>/edit/", views.MemberUpdateView.as_view(), name="member-edit"),
    path(
        "team/members/<uuid:pk>/remove/",
        views.MemberDeactivateView.as_view(),
        name="member-remove",
    ),
    path("team/coach/", views.CoachView.as_view(), name="coach"),
    path("team/submit/", views.SubmitView.as_view(), name="submit"),
    path(
        "team/change-requests/",
        views.ChangeRequestListView.as_view(),
        name="change-requests",
    ),
    path(
        "team/change-requests/new/",
        views.ChangeRequestCreateView.as_view(),
        name="change-request-new",
    ),
]

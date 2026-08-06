"""Participant-facing oral rounds UI routes (TZ §6.6, §15.2, §15.3).

Not yet wired into `config/urls.py` — that file is outside this app's
ownership. Whoever owns `config/` should add
`path("", include("apps.oral_rounds.urls"))` (see `apps.judges.urls` /
`apps.teams.urls`, which document the same situation for their apps).
"""

from django.urls import path

from apps.oral_rounds import views

app_name = "oral_rounds"

urlpatterns = [
    # Timer operator (§6.6) — token-only auth, no login.
    path(
        "timer/<uuid:round_id>/<str:token>/",
        views.OperatorView.as_view(),
        name="operator",
    ),
    path(
        "timer/<uuid:round_id>/<str:token>/state/",
        views.OperatorStateView.as_view(),
        name="operator-state",
    ),
    path(
        "timer/<uuid:round_id>/<str:token>/action/",
        views.OperatorActionView.as_view(),
        name="operator-action",
    ),
    # Judge oral evaluation.
    path("judge/rounds/", views.JudgeRoundsListView.as_view(), name="judge-rounds"),
    path(
        "judge/rounds/<uuid:pk>/evaluate/<uuid:team_id>/",
        views.JudgeEvaluateView.as_view(),
        name="judge-evaluate",
    ),
    # Team schedule.
    path("team/schedule/", views.TeamScheduleView.as_view(), name="team-schedule"),
]

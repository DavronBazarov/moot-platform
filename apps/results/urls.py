"""Public results + team-facing results UI routes (TZ FR-RES-006,007, §15.1,
§15.2).

Not yet wired into `config/urls.py` — that file is outside this app's
ownership. Whoever owns `config/` should add
`path("", include("apps.results.urls"))` (see `apps.oral_rounds.urls` /
`apps.memorandums.urls`, which document the same situation for their apps).
"""

from django.urls import path

from apps.results import views

app_name = "results"

urlpatterns = [
    path("results/", views.PublicResultsView.as_view(), name="public"),
    path("team/results/", views.TeamResultsView.as_view(), name="team-results"),
]

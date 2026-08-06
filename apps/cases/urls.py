"""Public + team-facing Case (Fabula) UI routes (TZ FR-CLA-001..005, §15.1, §15.2).

Not yet wired into `config/urls.py` (out of this app's ownership — see the note
at the top of `apps.teams.urls`, which follows the same pattern). Whoever owns
`config/` should add `path("", include("apps.cases.urls"))`.
"""

from django.urls import path

from apps.cases import views

app_name = "cases"

urlpatterns = [
    path("case/", views.CasePageView.as_view(), name="case"),
    path("clarifications/", views.ClarificationsView.as_view(), name="clarifications"),
    path("team/questions/", views.QuestionsView.as_view(), name="questions"),
]

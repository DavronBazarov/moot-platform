"""Judge-facing written evaluation UI routes (TZ FR-WEV-001..004, §15.3).

Not yet wired into `config/urls.py` — that file is outside this app's ownership
(see `apps.written_evaluations.file_urls`, which IS already wired in the same
way; and the identical situation in `apps.judges.urls`). Whoever owns `config/`
should add `path("", include("apps.written_evaluations.urls"))`.
"""

from django.urls import path

from apps.written_evaluations import views

app_name = "written_evaluations"

urlpatterns = [
    path("judge/assignments/", views.AssignmentsListView.as_view(), name="assignments"),
    path("judge/assignments/<uuid:pk>/", views.EvaluationView.as_view(), name="evaluate"),
]

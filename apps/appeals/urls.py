"""Team-facing appeals UI routes (TZ FR-APL-001,002,005, §15.2).

Not yet wired into `config/urls.py` — that file is outside this app's
ownership. Whoever owns `config/` should add
`path("", include("apps.appeals.urls"))` (see `apps.oral_rounds.urls` /
`apps.memorandums.urls`, which document the same situation for their apps).
"""

from django.urls import path

from apps.appeals import views

app_name = "appeals"

urlpatterns = [
    path("team/appeals/", views.AppealListView.as_view(), name="list"),
    path("team/appeals/new/", views.AppealCreateView.as_view(), name="create"),
]

from django.urls import path

from apps.judges import file_views

app_name = "judge_files"

urlpatterns = [
    path("files/judge-documents/<uuid:pk>/", file_views.judge_document, name="judge-document"),
]

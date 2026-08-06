from django.urls import path

from apps.written_evaluations import file_views

app_name = "evaluation_files"

urlpatterns = [
    path(
        "files/assignments/<uuid:assignment_id>/memorandum.pdf",
        file_views.assigned_memorandum_pdf,
        name="assigned-memorandum",
    ),
]

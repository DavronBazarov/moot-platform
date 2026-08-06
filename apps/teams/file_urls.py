from django.urls import path

from apps.teams import file_views

app_name = "team_files"

urlpatterns = [
    path(
        "files/members/<uuid:member_id>/<str:doc_type>/",
        file_views.member_document,
        name="member-document",
    ),
    path(
        "files/change-requests/<uuid:pk>/",
        file_views.change_request_document,
        name="change-request-document",
    ),
]

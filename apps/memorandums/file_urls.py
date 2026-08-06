from django.urls import path

from apps.memorandums import file_views

app_name = "memorandum_files"

urlpatterns = [
    path(
        "files/memorandums/<uuid:pk>/<str:kind>/",
        file_views.version_file,
        name="version-file",
    ),
]

from django.urls import path

from apps.certificates import views

app_name = "certificates"

urlpatterns = [
    path("certificates/verify/", views.verify, name="verify"),
    path("certificates/download/<str:code>/", views.download, name="download"),
]

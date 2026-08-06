from django.contrib import admin
from django.http import JsonResponse
from django.urls import path
from django.views.generic import TemplateView


def healthz(request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("healthz/", healthz, name="healthz"),
    path("", TemplateView.as_view(template_name="home.html"), name="home"),
]

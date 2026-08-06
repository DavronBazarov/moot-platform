from django.urls import path

from apps.common.views import ManagementDashboardView

app_name = "common"

urlpatterns = [
    path("management/", ManagementDashboardView.as_view(), name="management-dashboard"),
]

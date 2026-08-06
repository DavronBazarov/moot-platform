"""Admin reports hub + XLSX downloads + cross-season statistics.

TZ §23 (hisobotlar), §19 (mavsumlararo statistika), PLAN tasks 88-89.

New file — not yet wired into `config/urls.py` (out of this task's file
ownership; mirrors `apps/results/management_urls.py` and
`apps/oral_rounds/management_urls.py`). Integration step should add:
    path("", include("apps.common.report_urls"))
Until then, `reports:*` URL names won't resolve and any test relying on them
will fail with `NoReverseMatch` — expected until the integration step runs.
"""

from django.urls import path

from apps.common.report_views import ReportsHubView, StatisticsView, XlsxReportView

app_name = "reports"

urlpatterns = [
    path("management/reports/", ReportsHubView.as_view(), name="hub"),
    path("management/reports/statistics/", StatisticsView.as_view(), name="statistics"),
    path("management/reports/<slug:slug>.xlsx", XlsxReportView.as_view(), name="download"),
]

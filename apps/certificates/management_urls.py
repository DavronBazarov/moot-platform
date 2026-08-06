"""Admin-facing routes for certificate management (TZ FR-CER-001..005, §22).

New file — apps/certificates/{models,services,views,urls}.py (public verify/
download) are owned by another agent and are left untouched. Not yet wired
into config/urls.py (out of this task's file ownership); integration step
should add: path("", include("apps.certificates.management_urls"))
"""

from django.urls import path

from apps.certificates.management_views import (
    BulkGenerateView,
    CertificateGenerateView,
    CertificateListView,
    CertificateRevokeView,
    CertificateTemplateCreateView,
    CertificateTemplateListView,
    CertificateTemplateUpdateView,
    TemplatePreviewView,
)

app_name = "certs_mgmt"

urlpatterns = [
    path("management/certificates/", CertificateListView.as_view(), name="list"),
    path(
        "management/certificates/generate/",
        CertificateGenerateView.as_view(),
        name="generate",
    ),
    path(
        "management/certificates/<uuid:pk>/revoke/",
        CertificateRevokeView.as_view(),
        name="revoke",
    ),
    path(
        "management/certificates/bulk-generate/",
        BulkGenerateView.as_view(),
        name="bulk-generate",
    ),
    path(
        "management/certificates/templates/",
        CertificateTemplateListView.as_view(),
        name="templates",
    ),
    path(
        "management/certificates/templates/add/",
        CertificateTemplateCreateView.as_view(),
        name="template-add",
    ),
    path(
        "management/certificates/templates/<uuid:pk>/edit/",
        CertificateTemplateUpdateView.as_view(),
        name="template-edit",
    ),
    path(
        "management/certificates/templates/preview/",
        TemplatePreviewView.as_view(),
        name="template-preview",
    ),
]

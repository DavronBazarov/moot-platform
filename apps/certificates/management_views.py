"""Admin-facing certificate management UI (TZ FR-CER-001..005, §22).

New file — apps/certificates/{models,services,views,urls}.py (public verify/
download) are owned by another agent and are left untouched. Every mutation
goes through apps.certificates.services (`generate_certificate`,
`revoke_certificate`, `render_certificate_pdf`) — this module never builds a
PDF or serial number itself. Bulk generation is queued onto
`apps.certificates.tasks.bulk_generate_certificates` (a background Celery
task, FR-CER-002 §22) so a season with hundreds of people doesn't block the
request; this view only ever calls `.delay(...)`.
"""

from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import ListView

from apps.accounts.models import Roles
from apps.certificates import services
from apps.certificates.management_forms import (
    BulkGenerateForm,
    CertificateGenerateForm,
    CertificateRevokeForm,
    CertificateTemplateForm,
)
from apps.certificates.models import Certificate, CertificateTemplate, CertificateType
from apps.certificates.services import DEFAULT_TEMPLATE_HTML
from apps.certificates.tasks import bulk_generate_certificates
from apps.common.permissions import RoleRequiredMixin
from apps.competitions.models import Season

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)
PAGE_SIZE = 20

PREVIEW_DUMMY_CONTEXT = {
    "recipient_name": "Jane Doe",
    "role": "Participant",
    "team_name": "IDL-2026-A0001",
    "season_name": "International Digital Law Moot — preview",
    "award_title": "Best Memorandum",
    "serial_number": "IDL-2026-C00000",
    "verify_url": "https://example.com/certificates/verify/?code=preview",
}


class ManagementRoleMixin(RoleRequiredMixin):
    allowed_roles = MANAGEMENT_ROLES


def _error_text(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        return " ".join(exc.messages)
    return str(exc)


def _form_error_text(form) -> str:
    parts = []
    for field, errors in form.errors.items():
        label = _("General") if field == "__all__" else field
        parts.append(f"{label}: {' '.join(errors)}")
    return " ".join(parts) or _("Invalid input.")


def _list_url(season: str = "") -> str:
    url = reverse("certs_mgmt:list")
    return f"{url}?season={season}" if season else url


def _templates_url() -> str:
    return reverse("certs_mgmt:templates")


# -- Certificates (FR-CER-002..005) --------------------------------------------------


class CertificateListView(ManagementRoleMixin, ListView):
    """Filter by `?season=` `?type=` `?revoked=`."""

    model = Certificate
    template_name = "management/certificates/list.html"
    context_object_name = "certificates"
    paginate_by = PAGE_SIZE

    def get_queryset(self) -> QuerySet:
        queryset = Certificate.objects.select_related("season").order_by("-issued_at")
        season_id = self.request.GET.get("season", "").strip()
        if season_id:
            queryset = queryset.filter(season_id=season_id)
        cert_type = self.request.GET.get("type", "").strip()
        if cert_type:
            queryset = queryset.filter(recipient_type=cert_type)
        revoked = self.request.GET.get("revoked", "").strip()
        if revoked == "1":
            queryset = queryset.filter(revoked_at__isnull=False)
        elif revoked == "0":
            queryset = queryset.filter(revoked_at__isnull=True)
        return queryset

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["seasons"] = Season.objects.order_by("-year")
        context["type_choices"] = CertificateType.choices
        context["selected_season"] = self.request.GET.get("season", "")
        context["selected_type"] = self.request.GET.get("type", "")
        context["selected_revoked"] = self.request.GET.get("revoked", "")
        context["revoke_form"] = CertificateRevokeForm()
        context["bulk_form"] = BulkGenerateForm(
            initial={"season": self.request.GET.get("season", "")}
        )
        return context


class CertificateGenerateView(ManagementRoleMixin, View):
    """FR-CER-002,003: a single certificate, generated synchronously."""

    template_name = "management/certificates/form.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        return render(request, self.template_name, {"form": CertificateGenerateForm()})

    def post(self, request: HttpRequest) -> HttpResponse:
        form = CertificateGenerateForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {"form": form})
        data = form.cleaned_data
        try:
            certificate = services.generate_certificate(
                season=data["season"],
                recipient_type=data["recipient_type"],
                recipient_name=data["recipient_name"],
                actor=request.user,
                recipient_email=data["recipient_email"],
                recipient_reference=data["recipient_reference"],
                team_or_institution=data["team_or_institution"],
                award_title=data["award_title"],
                template=data.get("template"),
                base_url=request.build_absolute_uri("/")[:-1],
                request=request,
            )
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
            return render(request, self.template_name, {"form": form})
        messages.success(
            request, _("Certificate %(serial)s generated.") % {"serial": certificate.serial_number}
        )
        return redirect(_list_url(str(certificate.season_id)))


class CertificateRevokeView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        certificate = get_object_or_404(Certificate, pk=pk)
        form = CertificateRevokeForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("A reason is required to revoke a certificate."))
            return redirect(_list_url())
        try:
            services.revoke_certificate(
                certificate, actor=request.user, reason=form.cleaned_data["reason"], request=request
            )
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(
                request,
                _("Certificate %(serial)s revoked.") % {"serial": certificate.serial_number},
            )
        return redirect(_list_url())


class BulkGenerateView(ManagementRoleMixin, View):
    """FR-CER-002, §22: queues background generation; never blocks the request."""

    def post(self, request: HttpRequest) -> HttpResponseRedirect:
        form = BulkGenerateForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("Select a season."))
            return redirect(_list_url())
        season = form.cleaned_data["season"]
        bulk_generate_certificates.delay(
            season_id=str(season.pk),
            actor_id=str(request.user.pk),
            base_url=request.build_absolute_uri("/")[:-1],
        )
        messages.success(request, _("Bulk certificate generation started in background."))
        return redirect(_list_url(str(season.pk)))


# -- Templates (FR-CER-003, no service — plain CRUD) ----------------------------------


class CertificateTemplateListView(ManagementRoleMixin, ListView):
    model = CertificateTemplate
    template_name = "management/certificates/templates.html"
    context_object_name = "templates_list"

    def get_queryset(self) -> QuerySet:
        return CertificateTemplate.objects.select_related("season").order_by("-created_at")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        editing = None
        edit_pk = self.request.GET.get("edit", "").strip()
        if edit_pk:
            editing = CertificateTemplate.objects.filter(pk=edit_pk).first()
        context["editing_template"] = editing
        context["template_form"] = CertificateTemplateForm(instance=editing)
        context["default_template_html"] = DEFAULT_TEMPLATE_HTML
        return context


class CertificateTemplateCreateView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest) -> HttpResponseRedirect:
        form = CertificateTemplateForm(request.POST, request.FILES)
        if not form.is_valid():
            messages.error(request, _form_error_text(form))
            return redirect(_templates_url())
        template = form.save()
        messages.success(request, _('Template "%(name)s" created.') % {"name": template.name})
        return redirect(_templates_url())


class CertificateTemplateUpdateView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        template = get_object_or_404(CertificateTemplate, pk=pk)
        form = CertificateTemplateForm(request.POST, request.FILES, instance=template)
        if not form.is_valid():
            messages.error(request, _form_error_text(form))
            return redirect(f"{_templates_url()}?edit={pk}")
        form.save()
        messages.success(request, _('Template "%(name)s" updated.') % {"name": template.name})
        return redirect(_templates_url())


class TemplatePreviewView(ManagementRoleMixin, View):
    """Renders a dummy-context PDF straight from the posted (possibly
    unsaved) `html_template` — lets an admin preview edits before saving."""

    def post(self, request: HttpRequest) -> HttpResponse:
        html_source = request.POST.get("html_template", "").strip() or DEFAULT_TEMPLATE_HTML
        verify_url = PREVIEW_DUMMY_CONTEXT["verify_url"]
        context = {**PREVIEW_DUMMY_CONTEXT, "qr_data_uri": services._qr_data_uri(verify_url)}
        transient = CertificateTemplate(name="preview", html_template=html_source)
        pdf_bytes = services.render_certificate_pdf(context, transient)
        return HttpResponse(pdf_bytes, content_type="application/pdf")

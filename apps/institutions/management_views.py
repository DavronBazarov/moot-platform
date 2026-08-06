"""Admin-facing institution directory & dedup-merge views (TZ §12.3).

New file — apps/institutions/{models,urls,views}.py are owned by another agent
and are left untouched. Every view enforces server-side permission checks via
RoleRequiredMixin (TZ §18.2 — hiding a button is not protection).
"""

from __future__ import annotations

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views import View

from apps.accounts.models import Roles
from apps.common.permissions import RoleRequiredMixin
from apps.content.management_views import SearchableListView
from apps.institutions import services
from apps.institutions.models import Institution

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)


class ManagementRoleMixin(RoleRequiredMixin):
    allowed_roles = MANAGEMENT_ROLES


class InstitutionListView(SearchableListView):
    """Search by name/city/country; shows how many teams reference each institution."""

    model = Institution
    template_name = "management/institutions/list.html"
    context_object_name = "institutions"
    search_fields = ("name", "city", "country")

    def get_queryset(self) -> QuerySet:
        return (
            super()
            .get_queryset()
            .annotate(team_count=Count("teams", distinct=True))
            .order_by("name")
        )


class InstitutionMergeView(ManagementRoleMixin, View):
    """Pick a duplicate + a primary institution; repoints teams and deletes the duplicate."""

    template_name = "management/institutions/merge.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        institutions = Institution.objects.annotate(team_count=Count("teams", distinct=True))
        return render(request, self.template_name, {"institutions": institutions})

    def post(self, request: HttpRequest) -> HttpResponseRedirect:
        primary_id = request.POST.get("primary", "").strip()
        duplicate_id = request.POST.get("duplicate", "").strip()
        if not primary_id or not duplicate_id:
            messages.error(request, _("Select both a primary and a duplicate institution."))
            return redirect("institutions_mgmt:merge")
        if primary_id == duplicate_id:
            messages.error(request, _("Primary and duplicate institutions must be different."))
            return redirect("institutions_mgmt:merge")

        primary = get_object_or_404(Institution, pk=primary_id)
        duplicate = get_object_or_404(Institution, pk=duplicate_id)
        duplicate_name = duplicate.name
        try:
            services.merge_institutions(primary, duplicate, actor=request.user, request=request)
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        else:
            messages.success(
                request,
                _('Merged "%(duplicate)s" into "%(primary)s".')
                % {"duplicate": duplicate_name, "primary": primary.name},
            )
        return redirect("institutions_mgmt:list")

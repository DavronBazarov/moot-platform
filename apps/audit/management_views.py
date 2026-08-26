"""Admin-facing, read-only `AuditLog` viewer (TZ FR-AUD-001..003).

New file — `apps/audit/{views,urls}.py` are separate (currently empty) stubs
not touched here, per this task's file ownership. There is deliberately no
create/update/delete view anywhere in this module: FR-AUD-003 requires audit
history to be immutable, and `apps.audit.admin.AuditLogAdmin` already blocks
add/change/delete in django-admin — this viewer must not reopen that door.

Reuses `apps.content.management_views.SearchableListView` for the `q` search
param, same as `apps.judges.management_views.JudgeListView` and
`apps.cases.management_views.CaseFileListView` already do.

Not yet wired into `config/urls.py` (integration step, out of this task's
file ownership) — mirrors `apps/content/management_urls.py`. Integration
step should add:
    path("", include("apps.audit.management_urls"))
"""

from __future__ import annotations

import json
from typing import Any

from django.db.models import QuerySet
from django.views.generic import DetailView

from apps.accounts.models import Roles
from apps.audit.models import AuditLog
from apps.common.permissions import RoleRequiredMixin
from apps.content.management_views import SearchableListView

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)


class ManagementRoleMixin(RoleRequiredMixin):
    allowed_roles = MANAGEMENT_ROLES


def _pretty_json(data: dict | None) -> str | None:
    if data is None:
        return None
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False)


class AuditLogListView(SearchableListView):
    """`management/audit/` — search actor name/phone, object_id and action, filter
    `?action=` (populated from distinct actions) and `?object_type=`."""

    model = AuditLog
    template_name = "management/audit/list.html"
    context_object_name = "audit_logs"
    # Jadvalda ijrochi ismi bilan ko'rsatiladi (`actor.display_name`), shuning
    # uchun qidiruv ham ismni bilishi kerak — faqat telefon yetarli emas.
    search_fields = (
        "actor__first_name",
        "actor__last_name",
        "actor__phone",
        "object_id",
        "action",
    )

    def get_queryset(self) -> QuerySet[AuditLog]:
        queryset = super().get_queryset().select_related("actor")
        action = self.request.GET.get("action", "").strip()
        if action:
            queryset = queryset.filter(action=action)
        object_type = self.request.GET.get("object_type", "").strip()
        if object_type:
            queryset = queryset.filter(object_type=object_type)
        return queryset

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["actions"] = list(
            AuditLog.objects.order_by("action").values_list("action", flat=True).distinct()
        )
        context["object_types"] = list(
            AuditLog.objects.order_by("object_type")
            .values_list("object_type", flat=True)
            .distinct()
        )
        context["selected_action"] = self.request.GET.get("action", "")
        context["selected_object_type"] = self.request.GET.get("object_type", "")
        return context


class AuditLogDetailView(ManagementRoleMixin, DetailView):
    """`<uuid:pk>/` — before/after JSON, IP, user agent. Read-only (FR-AUD-003):
    no form, no POST handler, nothing here mutates the record."""

    model = AuditLog
    template_name = "management/audit/detail.html"
    context_object_name = "audit_log"

    def get_queryset(self) -> QuerySet[AuditLog]:
        return AuditLog.objects.select_related("actor")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        audit_log: AuditLog = self.object
        context["before_json"] = _pretty_json(audit_log.before_data)
        context["after_json"] = _pretty_json(audit_log.after_data)
        return context

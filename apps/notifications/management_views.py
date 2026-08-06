"""Admin-facing, read-mostly `EmailLog` viewer (TZ §12.13, §23 email nazorati).

New file — `apps/notifications/{views,urls}.py` (the user-facing notification
cabinet) are owned by this same task but stay separate: this module is
management-only (`RoleRequiredMixin`, admin+superadmin), the other is
`LoginRequiredMixin` for any authenticated user. There is no detail view —
the list plus a per-row "Retry" action is the whole surface (TZ brief).

Reuses `apps.content.management_views.SearchableListView` for the `q` search
param, same as `apps.judges.management_views.JudgeListView` and
`apps.cases.management_views.CaseFileListView` already do.

Not yet wired into `config/urls.py` (integration step, out of this task's
file ownership) — mirrors `apps/content/management_urls.py`. Integration
step should add:
    path("", include("apps.notifications.management_urls"))
"""

from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.utils.translation import gettext as _
from django.views import View

from apps.accounts.models import Roles
from apps.common.permissions import RoleRequiredMixin
from apps.content.management_views import SearchableListView
from apps.notifications.models import EmailLog, EmailStatus
from apps.notifications.tasks import send_email_task

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)


class ManagementRoleMixin(RoleRequiredMixin):
    allowed_roles = MANAGEMENT_ROLES


class EmailLogListView(SearchableListView):
    """`management/emails/` — search recipient/subject, filter `?status=`."""

    model = EmailLog
    template_name = "management/emails/list.html"
    context_object_name = "email_logs"
    search_fields = ("recipient", "subject")

    def get_queryset(self) -> QuerySet[EmailLog]:
        queryset = super().get_queryset()
        status = self.request.GET.get("status", "").strip()
        if status:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["status_choices"] = EmailStatus.choices
        context["selected_status"] = self.request.GET.get("status", "")
        return context


class EmailLogRetryView(ManagementRoleMixin, View):
    """`POST management/emails/<uuid:pk>/retry/` — re-queues via Celery.

    Only ever re-queues a `failed` log (TZ brief); any other status is a
    no-op with a message, since retrying a `queued`/`sent` email risks
    duplicate sends.
    """

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        email_log = get_object_or_404(EmailLog, pk=pk)
        if email_log.status != EmailStatus.FAILED:
            messages.error(request, _("Only failed emails can be retried."))
            return redirect("notifications_mgmt:emails_list")
        send_email_task.delay(str(email_log.pk))
        messages.success(request, _("Email re-queued."))
        return redirect("notifications_mgmt:emails_list")

"""Admin-facing, read-mostly `EmailLog` viewer (TZ §12.13, §23 email nazorati).

`apps/notifications/{views,urls}.py` (the user-facing notification cabinet)
stay separate: this module is management-only (`RoleRequiredMixin`,
admin+superadmin), the other is `LoginRequiredMixin` for any authenticated
user. There is no detail view — the list plus a per-row "Retry" action is the
whole surface (TZ brief).

Reuses `apps.content.management_views.SearchableListView` for the `q` search
param, same as `apps.audit.management_views.AuditLogListView` and
`apps.judges.management_views.JudgeListView` already do.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from django.contrib import messages
from django.db.models import Count, Q, QuerySet
from django.http import HttpRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views import View

from apps.accounts.models import Roles
from apps.audit.services import log_action
from apps.common.permissions import RoleRequiredMixin
from apps.content.management_views import SearchableListView
from apps.notifications.email import enqueue
from apps.notifications.models import EmailLog, EmailStatus

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)

# "Ish holati" oynasi — bugungi 24 soatlik tilim, "hozir pochta ishlayaptimi"
# degan savolga javob beradi.
SUMMARY_WINDOW = timedelta(hours=24)


class ManagementRoleMixin(RoleRequiredMixin):
    allowed_roles = MANAGEMENT_ROLES


class EmailLogListView(SearchableListView):
    """`management/emails/` — search recipient/subject, filter `?status=`/`?template=`.

    Jadval ustida qo'shimcha "so'nggi 24 soatda queued/sent/failed" nishonlari
    turadi — bularni hech kim qo'lda so'rov yozib chiqarmasin deb.
    """

    model = EmailLog
    template_name = "management/emails/list.html"
    context_object_name = "email_logs"
    search_fields = ("recipient", "subject")

    def get_queryset(self) -> QuerySet[EmailLog]:
        queryset = super().get_queryset()
        status = self.request.GET.get("status", "").strip()
        if status:
            queryset = queryset.filter(status=status)
        template = self.request.GET.get("template", "").strip()
        if template:
            queryset = queryset.filter(template=template)
        return queryset

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["status_choices"] = EmailStatus.choices
        context["selected_status"] = self.request.GET.get("status", "")
        # Filtrdagi tanlovlar — audit sahifasi `action`/`object_type`ni qanday
        # quradi, aynan shunday: bazada haqiqatan bor qiymatlar, statik ro'yxat
        # emas (yangi shablon qo'shilganda bu joyni yangilash unutilmasin deb).
        context["templates"] = list(
            EmailLog.objects.order_by("template").values_list("template", flat=True).distinct()
        )
        context["selected_template"] = self.request.GET.get("template", "")

        since = timezone.now() - SUMMARY_WINDOW
        # Uchta alohida so'rov (uch marta bazaga borish) o'rniga BITTA —
        # shartli `Count` bilan uchala holatni bir yo'la sanaydi.
        context.update(
            EmailLog.objects.filter(created_at__gte=since).aggregate(
                queued_24h=Count("pk", filter=Q(status=EmailStatus.QUEUED)),
                sent_24h=Count("pk", filter=Q(status=EmailStatus.SENT)),
                failed_24h=Count("pk", filter=Q(status=EmailStatus.FAILED)),
            )
        )
        return context


class EmailLogRetryView(ManagementRoleMixin, View):
    """`POST management/emails/<uuid:pk>/retry/` — re-queues via `enqueue()`.

    Only ever re-queues a `failed` log (TZ brief); any other status is a
    no-op with a message, since retrying a `queued`/`sent` email risks a
    duplicate send. `enqueue()` re-renders the message from the stored
    `context` at send time — token mails rebuild their token then, so nothing
    secret has to survive between the original attempt and this one.
    """

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        email_log = get_object_or_404(EmailLog, pk=pk)
        if email_log.status != EmailStatus.FAILED:
            messages.error(request, _("Only failed emails can be retried."))
            return redirect("notifications_mgmt:emails-list")

        enqueue(email_log.pk)
        # TZ §21: `context` HECH QACHON audit yukiga tushmaydi — u maxfiy
        # bo'lmasa ham, jurnalning o'zi allaqachon uni saqlaydi va bu yerda
        # takrorlashning hojati yo'q.
        log_action(
            actor=request.user,
            action="email.retried",
            obj=email_log,
            after={"recipient": email_log.recipient, "template": email_log.template},
            request=request,
        )
        messages.success(request, _("Email re-queued."))
        return redirect("notifications_mgmt:emails-list")

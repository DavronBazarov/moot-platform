"""User-facing notification cabinet (TZ FR-NOT-002).

Any authenticated user — team representative, judge, admin, superadmin — has
their own notification inbox. There is no role check beyond being logged in:
the queryset is always scoped to `request.user`, so a foreign notification
UUID 404s rather than leaking another user's data (TZ security invariant #3).

Email has been removed from the project (`docs/tz-chetlashish.md`), so this
cabinet is the only channel a user has: every event that used to be mailed is
written here by `apps.notifications.services`.
"""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import ListView

from apps.notifications.models import Notification
from apps.notifications.selectors import user_notifications
from apps.notifications.services import unread_count

PAGE_SIZE = 20


class NotificationListView(LoginRequiredMixin, ListView):
    """`notifications/` — the caller's own notifications, unread first."""

    model = Notification
    template_name = "notifications/list.html"
    context_object_name = "notifications"
    paginate_by = PAGE_SIZE

    def get_queryset(self) -> QuerySet[Notification]:
        return user_notifications(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["unread_count"] = unread_count(self.request.user)
        return context


class MarkReadView(LoginRequiredMixin, View):
    """`POST notifications/<uuid:pk>/read/` — own notifications only.

    Scoping the lookup by `user=request.user` means a foreign notification's
    pk 404s instead of raising `PermissionDenied` — it does not exist from
    this caller's point of view.
    """

    def post(self, request: HttpRequest, pk) -> HttpResponse:
        notification = get_object_or_404(Notification, pk=pk, user=request.user)
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at", "updated_at"])
        messages.success(request, _("Notification marked as read."))
        return redirect(reverse("notifications:list"))


class MarkAllReadView(LoginRequiredMixin, View):
    """`POST notifications/mark-all-read/`."""

    def post(self, request: HttpRequest) -> HttpResponse:
        Notification.objects.filter(user=request.user, read_at__isnull=True).update(
            read_at=timezone.now(), updated_at=timezone.now()
        )
        messages.success(request, _("All notifications marked as read."))
        return redirect(reverse("notifications:list"))

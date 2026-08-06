"""Management panel entry point (TZ §15.4, PLAN task 24)."""

from __future__ import annotations

from typing import Any

from django.views.generic import TemplateView

from apps.accounts.models import Roles
from apps.common.permissions import RoleRequiredMixin

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)


class ManagementDashboardView(RoleRequiredMixin, TemplateView):
    """Landing page of the admin management panel: headline counts + quick links."""

    allowed_roles = MANAGEMENT_ROLES
    template_name = "management/dashboard.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        # Imported lazily to avoid import cycles at app-loading time (common is loaded
        # first in INSTALLED_APPS, before competitions/content are ready).
        from apps.competitions.models import Season
        from apps.content.models import NewsPost, NewsStatus, OfficialDocument, Sponsor

        context = super().get_context_data(**kwargs)
        context["season_count"] = Season.objects.count()
        context["published_news_count"] = NewsPost.objects.filter(
            status=NewsStatus.PUBLISHED
        ).count()
        context["active_sponsor_count"] = Sponsor.objects.filter(is_active=True).count()
        context["public_document_count"] = OfficialDocument.objects.filter(is_public=True).count()
        context["current_season"] = Season.objects.filter(is_current=True).first()
        return context

"""Admin-facing CRUD views for content models (TZ §15.4, PLAN tasks 18-22).

New file — does not touch apps/content/views.py, urls.py, models.py or admin.py,
which are owned by another agent. Every view enforces server-side permission
checks via RoleRequiredMixin (TZ §18.2 — hiding a button is not protection).
"""

from __future__ import annotations

from typing import Any, ClassVar

from django.db.models import Q, QuerySet
from django.urls import reverse, reverse_lazy
from django.utils.translation import gettext_lazy as _
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from apps.accounts.models import Roles
from apps.common.permissions import RoleRequiredMixin
from apps.content.management_forms import (
    MediaItemForm,
    NewsPostForm,
    OfficialDocumentForm,
    OpportunityForm,
    SponsorForm,
)
from apps.content.models import MediaItem, NewsPost, OfficialDocument, Opportunity, Sponsor

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)
PAGE_SIZE = 20


class ManagementRoleMixin(RoleRequiredMixin):
    allowed_roles = MANAGEMENT_ROLES


class SearchableListView(ManagementRoleMixin, ListView):
    """Table list view with a `q` search param (icontains, OR'd across `search_fields`)
    and pagination."""

    paginate_by = PAGE_SIZE
    search_fields: ClassVar[tuple[str, ...]] = ()

    def get_queryset(self) -> QuerySet:
        queryset = super().get_queryset()
        query = self.request.GET.get("q", "").strip()
        if query and self.search_fields:
            condition = Q()
            for field_name in self.search_fields:
                condition |= Q(**{f"{field_name}__icontains": query})
            queryset = queryset.filter(condition)
        return queryset

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["q"] = self.request.GET.get("q", "")
        return context


class ManagementDeleteView(ManagementRoleMixin, DeleteView):
    """Shared confirm-then-destroy view: GET renders the confirm template, the
    delete itself only ever happens on POST (Django's default DeleteView behaviour)."""

    template_name = "management/content/confirm_delete.html"
    list_url_name: str = ""
    type_label: str = _("item")

    def get_success_url(self) -> str:
        return reverse(self.list_url_name)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["list_url"] = reverse(self.list_url_name)
        context["type_label"] = self.type_label
        return context


# -- News ------------------------------------------------------------------


class NewsListView(SearchableListView):
    model = NewsPost
    template_name = "management/content/news_list.html"
    context_object_name = "news_posts"
    search_fields = ("title",)


class NewsCreateView(ManagementRoleMixin, CreateView):
    model = NewsPost
    form_class = NewsPostForm
    template_name = "management/content/news_form.html"
    context_object_name = "news_post"
    success_url = reverse_lazy("content_mgmt:news_list")

    def form_valid(self, form: NewsPostForm):
        form.instance.author = self.request.user
        return super().form_valid(form)


class NewsUpdateView(ManagementRoleMixin, UpdateView):
    model = NewsPost
    form_class = NewsPostForm
    template_name = "management/content/news_form.html"
    context_object_name = "news_post"
    success_url = reverse_lazy("content_mgmt:news_list")


class NewsDeleteView(ManagementDeleteView):
    model = NewsPost
    list_url_name = "content_mgmt:news_list"
    type_label = _("news post")


# -- Documents ---------------------------------------------------------------


class DocumentListView(SearchableListView):
    model = OfficialDocument
    template_name = "management/content/documents_list.html"
    context_object_name = "documents"
    search_fields = ("title",)


class DocumentCreateView(ManagementRoleMixin, CreateView):
    model = OfficialDocument
    form_class = OfficialDocumentForm
    template_name = "management/content/documents_form.html"
    context_object_name = "document"
    success_url = reverse_lazy("content_mgmt:documents_list")


class DocumentUpdateView(ManagementRoleMixin, UpdateView):
    model = OfficialDocument
    form_class = OfficialDocumentForm
    template_name = "management/content/documents_form.html"
    context_object_name = "document"
    success_url = reverse_lazy("content_mgmt:documents_list")


class DocumentDeleteView(ManagementDeleteView):
    model = OfficialDocument
    list_url_name = "content_mgmt:documents_list"
    type_label = _("document")


# -- Media ---------------------------------------------------------------------


class MediaListView(SearchableListView):
    model = MediaItem
    template_name = "management/content/media_list.html"
    context_object_name = "media_items"
    search_fields = ("title",)


class MediaCreateView(ManagementRoleMixin, CreateView):
    model = MediaItem
    form_class = MediaItemForm
    template_name = "management/content/media_form.html"
    context_object_name = "media_item"
    success_url = reverse_lazy("content_mgmt:media_list")


class MediaUpdateView(ManagementRoleMixin, UpdateView):
    model = MediaItem
    form_class = MediaItemForm
    template_name = "management/content/media_form.html"
    context_object_name = "media_item"
    success_url = reverse_lazy("content_mgmt:media_list")


class MediaDeleteView(ManagementDeleteView):
    model = MediaItem
    list_url_name = "content_mgmt:media_list"
    type_label = _("media item")


# -- Sponsors --------------------------------------------------------------------


class SponsorListView(SearchableListView):
    model = Sponsor
    template_name = "management/content/sponsors_list.html"
    context_object_name = "sponsors"
    search_fields = ("name",)


class SponsorCreateView(ManagementRoleMixin, CreateView):
    model = Sponsor
    form_class = SponsorForm
    template_name = "management/content/sponsors_form.html"
    context_object_name = "sponsor"
    success_url = reverse_lazy("content_mgmt:sponsors_list")


class SponsorUpdateView(ManagementRoleMixin, UpdateView):
    model = Sponsor
    form_class = SponsorForm
    template_name = "management/content/sponsors_form.html"
    context_object_name = "sponsor"
    success_url = reverse_lazy("content_mgmt:sponsors_list")


class SponsorDeleteView(ManagementDeleteView):
    model = Sponsor
    list_url_name = "content_mgmt:sponsors_list"
    type_label = _("sponsor")


# -- Opportunities ---------------------------------------------------------------


class OpportunityListView(SearchableListView):
    model = Opportunity
    template_name = "management/content/opportunities_list.html"
    context_object_name = "opportunities"
    search_fields = ("title",)


class OpportunityCreateView(ManagementRoleMixin, CreateView):
    model = Opportunity
    form_class = OpportunityForm
    template_name = "management/content/opportunities_form.html"
    context_object_name = "opportunity"
    success_url = reverse_lazy("content_mgmt:opportunities_list")


class OpportunityUpdateView(ManagementRoleMixin, UpdateView):
    model = Opportunity
    form_class = OpportunityForm
    template_name = "management/content/opportunities_form.html"
    context_object_name = "opportunity"
    success_url = reverse_lazy("content_mgmt:opportunities_list")


class OpportunityDeleteView(ManagementDeleteView):
    model = Opportunity
    list_url_name = "content_mgmt:opportunities_list"
    type_label = _("opportunity")

"""Admin-facing CRUD views for content models (TZ §15.4, PLAN tasks 18-22).

New file — does not touch apps/content/views.py, urls.py, models.py or admin.py,
which are owned by another agent. Every view enforces server-side permission
checks via RoleRequiredMixin (TZ §18.2 — hiding a button is not protection).
"""

from __future__ import annotations

from typing import Any, ClassVar

from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Q, QuerySet
from django.http import Http404
from django.urls import reverse, reverse_lazy
from django.utils.translation import gettext_lazy as _
from django.views.generic import CreateView, DeleteView, ListView, TemplateView, UpdateView

from apps.accounts.models import Roles
from apps.audit.services import log_action
from apps.common.i18n_fields import (
    CONTENT_FALLBACK_LANGUAGE,
    LANGUAGE_SUFFIXES,
    translated_search_fields,
)
from apps.common.permissions import RoleRequiredMixin
from apps.content.management_forms import (
    FaqItemForm,
    MediaItemForm,
    NewsPostForm,
    OfficialDocumentForm,
    OpportunityForm,
    SitePageForm,
    SiteSettingForm,
    SponsorForm,
)
from apps.content.models import (
    FaqItem,
    MediaItem,
    NewsPost,
    OfficialDocument,
    Opportunity,
    SitePage,
    SitePageSlug,
    SiteSetting,
    Sponsor,
)

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)
PAGE_SIZE = 20


class ManagementRoleMixin(RoleRequiredMixin):
    allowed_roles = MANAGEMENT_ROLES


class SiteSettingsRoleMixin(RoleRequiredMixin):
    """Sayt identifikatsiyasi (tashkilotchi, aloqa, ijtimoiy havolalar) kamdan-kam
    o'zgaradi va xatosi butun saytda ko'rinadi — shuning uchun oddiy administrator
    emas, faqat superadministrator (`User.is_site_admin` bilan bir xil chegara)."""

    allowed_roles = (Roles.SUPERADMIN,)


class TranslatedFormViewMixin:
    """Opens the form on the language tab the admin arrived from.

    `{% edit_link %}` on the public site appends `?lang=ru`, so a wrong Russian
    sentence leads straight to the Russian field instead of a twenty-field wall.
    An unknown or missing value falls back to Uzbek; after a failed POST the tab
    holding the error wins, otherwise the error would be hidden behind a tab.
    """

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)  # type: ignore[misc]
        context["active_lang"] = self.active_form_language(context.get("form"))
        return context

    def active_form_language(self, form: Any = None) -> str:
        if form is not None and getattr(form, "is_bound", False):
            failed = form.first_language_with_errors()
            if failed:
                return failed
        requested = (self.request.GET.get("lang") or "").split("-")[0]  # type: ignore[attr-defined]
        return requested if requested in LANGUAGE_SUFFIXES else CONTENT_FALLBACK_LANGUAGE


class ManagementFormViewMixin(SuccessMessageMixin, TranslatedFormViewMixin):
    """Language tab + the "it was saved" confirmation for a create/edit form.

    The confirmation is emitted in exactly one place (`SuccessMessageMixin`);
    a view only declares its own `success_message`. The audit-logged views
    further down message themselves and therefore stay on the plain
    `TranslatedFormViewMixin` — otherwise the admin would be told twice.
    """


def _jsonable(value: Any) -> Any:
    """Audit `before`/`after` JSONField'ga tushadi — model/sana/fayl str bo'ladi."""
    if value is None or isinstance(value, bool | int | float | str):
        return value
    return str(value)


def _changed_snapshot(form: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """Only the fields the admin actually changed, before and after.

    Writing the whole object into the audit log would bury the one edited
    sentence under twenty unchanged ones.
    """
    changed = form.changed_data
    before = {name: _jsonable(form.initial.get(name)) for name in changed}
    after = {name: _jsonable(form.cleaned_data.get(name)) for name in changed}
    return before, after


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


class ManagementDeleteView(ManagementRoleMixin, SuccessMessageMixin, DeleteView):
    """Shared confirm-then-destroy view: GET renders the confirm template, the
    delete itself only ever happens on POST (Django's default DeleteView behaviour).

    The "deleted" confirmation comes from `SuccessMessageMixin` — subclasses
    only declare `success_message`; `FaqDeleteView` messages itself and leaves
    it empty so the admin is not told twice."""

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
    search_fields = translated_search_fields("title")


class NewsCreateView(ManagementRoleMixin, ManagementFormViewMixin, CreateView):
    model = NewsPost
    form_class = NewsPostForm
    template_name = "management/content/news_form.html"
    context_object_name = "news_post"
    success_url = reverse_lazy("content_mgmt:news_list")
    success_message = _("News post added.")

    def form_valid(self, form: NewsPostForm):
        form.instance.author = self.request.user
        return super().form_valid(form)


class NewsUpdateView(ManagementRoleMixin, ManagementFormViewMixin, UpdateView):
    model = NewsPost
    form_class = NewsPostForm
    template_name = "management/content/news_form.html"
    context_object_name = "news_post"
    success_url = reverse_lazy("content_mgmt:news_list")
    success_message = _("News post saved.")


class NewsDeleteView(ManagementDeleteView):
    model = NewsPost
    list_url_name = "content_mgmt:news_list"
    type_label = _("news post")
    success_message = _("News post deleted.")


# -- Documents ---------------------------------------------------------------


class DocumentListView(SearchableListView):
    model = OfficialDocument
    template_name = "management/content/documents_list.html"
    context_object_name = "documents"
    search_fields = translated_search_fields("title")


class DocumentCreateView(ManagementRoleMixin, ManagementFormViewMixin, CreateView):
    model = OfficialDocument
    form_class = OfficialDocumentForm
    template_name = "management/content/documents_form.html"
    context_object_name = "document"
    success_url = reverse_lazy("content_mgmt:documents_list")
    success_message = _("Document added.")


class DocumentUpdateView(ManagementRoleMixin, ManagementFormViewMixin, UpdateView):
    model = OfficialDocument
    form_class = OfficialDocumentForm
    template_name = "management/content/documents_form.html"
    context_object_name = "document"
    success_url = reverse_lazy("content_mgmt:documents_list")
    success_message = _("Document saved.")


class DocumentDeleteView(ManagementDeleteView):
    model = OfficialDocument
    list_url_name = "content_mgmt:documents_list"
    type_label = _("document")
    success_message = _("Document deleted.")


# -- Media ---------------------------------------------------------------------


class MediaListView(SearchableListView):
    model = MediaItem
    template_name = "management/content/media_list.html"
    context_object_name = "media_items"
    search_fields = translated_search_fields("title")


class MediaCreateView(ManagementRoleMixin, ManagementFormViewMixin, CreateView):
    model = MediaItem
    form_class = MediaItemForm
    template_name = "management/content/media_form.html"
    context_object_name = "media_item"
    success_url = reverse_lazy("content_mgmt:media_list")
    success_message = _("Media item added.")


class MediaUpdateView(ManagementRoleMixin, ManagementFormViewMixin, UpdateView):
    model = MediaItem
    form_class = MediaItemForm
    template_name = "management/content/media_form.html"
    context_object_name = "media_item"
    success_url = reverse_lazy("content_mgmt:media_list")
    success_message = _("Media item saved.")


class MediaDeleteView(ManagementDeleteView):
    model = MediaItem
    list_url_name = "content_mgmt:media_list"
    type_label = _("media item")
    success_message = _("Media item deleted.")


# -- Sponsors --------------------------------------------------------------------


class SponsorListView(SearchableListView):
    model = Sponsor
    template_name = "management/content/sponsors_list.html"
    context_object_name = "sponsors"
    search_fields = ("name",)


class SponsorCreateView(ManagementRoleMixin, ManagementFormViewMixin, CreateView):
    model = Sponsor
    form_class = SponsorForm
    template_name = "management/content/sponsors_form.html"
    context_object_name = "sponsor"
    success_url = reverse_lazy("content_mgmt:sponsors_list")
    success_message = _("Sponsor added.")


class SponsorUpdateView(ManagementRoleMixin, ManagementFormViewMixin, UpdateView):
    model = Sponsor
    form_class = SponsorForm
    template_name = "management/content/sponsors_form.html"
    context_object_name = "sponsor"
    success_url = reverse_lazy("content_mgmt:sponsors_list")
    success_message = _("Sponsor saved.")


class SponsorDeleteView(ManagementDeleteView):
    model = Sponsor
    list_url_name = "content_mgmt:sponsors_list"
    type_label = _("sponsor")
    success_message = _("Sponsor deleted.")


# -- Opportunities ---------------------------------------------------------------


class OpportunityListView(SearchableListView):
    model = Opportunity
    template_name = "management/content/opportunities_list.html"
    context_object_name = "opportunities"
    search_fields = translated_search_fields("title")


class OpportunityCreateView(ManagementRoleMixin, ManagementFormViewMixin, CreateView):
    model = Opportunity
    form_class = OpportunityForm
    template_name = "management/content/opportunities_form.html"
    context_object_name = "opportunity"
    success_url = reverse_lazy("content_mgmt:opportunities_list")
    success_message = _("Opportunity added.")


class OpportunityUpdateView(ManagementRoleMixin, ManagementFormViewMixin, UpdateView):
    model = Opportunity
    form_class = OpportunityForm
    template_name = "management/content/opportunities_form.html"
    context_object_name = "opportunity"
    success_url = reverse_lazy("content_mgmt:opportunities_list")
    success_message = _("Opportunity saved.")


class OpportunityDeleteView(ManagementDeleteView):
    model = Opportunity
    list_url_name = "content_mgmt:opportunities_list"
    type_label = _("opportunity")
    success_message = _("Opportunity deleted.")


# -- Site pages ------------------------------------------------------------------


class SitePageListView(ManagementRoleMixin, TemplateView):
    """The four fixed pages — no create, no delete.

    The list is built from `SitePageSlug`, not from the table, so a page whose
    row was never seeded still shows up (and gets created on first save)
    instead of silently disappearing from the panel.
    """

    template_name = "management/content/pages_list.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        existing = {page.slug: page for page in SitePage.objects.all()}
        context["page_entries"] = [
            {"slug": value, "label": label, "page": existing.get(value)}
            for value, label in SitePageSlug.choices
        ]
        return context


class SitePageUpdateView(ManagementRoleMixin, TranslatedFormViewMixin, UpdateView):
    model = SitePage
    form_class = SitePageForm
    template_name = "management/content/page_form.html"
    context_object_name = "page"
    success_url = reverse_lazy("content_mgmt:pages_list")

    def get_object(self, queryset: QuerySet | None = None) -> SitePage:
        slug = self.kwargs["slug"]
        if slug not in SitePageSlug.values:
            raise Http404(f"Unknown site page: {slug}")
        # Not `get_or_create`: a GET must not write. An unsaved instance renders
        # an empty form and the first save creates the row.
        return SitePage.objects.filter(slug=slug).first() or SitePage(slug=slug)

    def form_valid(self, form: SitePageForm):
        before, after = _changed_snapshot(form)
        form.instance.updated_by = self.request.user
        response = super().form_valid(form)
        log_action(
            actor=self.request.user,
            action="content.page.update",
            obj=self.object,
            before=before,
            after=after,
            request=self.request,
        )
        messages.success(self.request, _("Page saved."))
        return response


# -- FAQ ---------------------------------------------------------------------------


class FaqListView(SearchableListView):
    model = FaqItem
    template_name = "management/content/faq_list.html"
    context_object_name = "faq_items"
    search_fields = translated_search_fields("question")


class FaqCreateView(ManagementRoleMixin, TranslatedFormViewMixin, CreateView):
    model = FaqItem
    form_class = FaqItemForm
    template_name = "management/content/faq_form.html"
    context_object_name = "faq_item"
    success_url = reverse_lazy("content_mgmt:faq_list")

    def form_valid(self, form: FaqItemForm):
        response = super().form_valid(form)
        log_action(
            actor=self.request.user,
            action="content.faq.create",
            obj=self.object,
            after={name: _jsonable(value) for name, value in form.cleaned_data.items()},
            request=self.request,
        )
        messages.success(self.request, _("Question added."))
        return response


class FaqUpdateView(ManagementRoleMixin, TranslatedFormViewMixin, UpdateView):
    model = FaqItem
    form_class = FaqItemForm
    template_name = "management/content/faq_form.html"
    context_object_name = "faq_item"
    success_url = reverse_lazy("content_mgmt:faq_list")

    def form_valid(self, form: FaqItemForm):
        before, after = _changed_snapshot(form)
        response = super().form_valid(form)
        log_action(
            actor=self.request.user,
            action="content.faq.update",
            obj=self.object,
            before=before,
            after=after,
            request=self.request,
        )
        messages.success(self.request, _("Question saved."))
        return response


class FaqDeleteView(ManagementDeleteView):
    model = FaqItem
    list_url_name = "content_mgmt:faq_list"
    type_label = _("question")

    def form_valid(self, form):
        # `Model.delete()` clears the pk, so the audit trail is captured first.
        item = self.get_object()
        object_id = str(item.pk)
        before = {
            "question_uz": item.question_uz,
            "display_order": item.display_order,
            "is_active": item.is_active,
        }
        response = super().form_valid(form)
        log_action(
            actor=self.request.user,
            action="content.faq.delete",
            object_type="FaqItem",
            object_id=object_id,
            before=before,
            request=self.request,
        )
        messages.success(self.request, _("Question deleted."))
        return response


# -- Site settings -----------------------------------------------------------------


class SiteSettingsUpdateView(SiteSettingsRoleMixin, TranslatedFormViewMixin, UpdateView):
    """The single site-wide record. Read through `SiteSetting.load()` everywhere
    else; edited straight from the database here so a stale cache entry can never
    be written back over a fresh edit."""

    model = SiteSetting
    form_class = SiteSettingForm
    template_name = "management/content/site_settings_form.html"
    context_object_name = "site_setting"
    success_url = reverse_lazy("content_mgmt:site_settings")

    def get_object(self, queryset: QuerySet | None = None) -> SiteSetting:
        return SiteSetting.objects.order_by("created_at").first() or SiteSetting()

    def form_valid(self, form: SiteSettingForm):
        before, after = _changed_snapshot(form)
        response = super().form_valid(form)
        log_action(
            actor=self.request.user,
            action="content.settings.update",
            obj=self.object,
            before=before,
            after=after,
            request=self.request,
        )
        messages.success(self.request, _("Site settings saved."))
        return response

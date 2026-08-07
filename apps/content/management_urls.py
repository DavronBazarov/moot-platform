"""Admin-facing routes for content CRUD (TZ §15.4, PLAN tasks 18-22).

New file — apps/content/urls.py (public routes) is owned by another agent and is
left untouched. Not yet wired into config/urls.py (out of this task's file
ownership); integration step should add:
    path("", include("apps.content.management_urls"))
"""

from django.urls import path

from apps.content.management_views import (
    DocumentCreateView,
    DocumentDeleteView,
    DocumentListView,
    DocumentUpdateView,
    FaqCreateView,
    FaqDeleteView,
    FaqListView,
    FaqUpdateView,
    MediaCreateView,
    MediaDeleteView,
    MediaListView,
    MediaUpdateView,
    NewsCreateView,
    NewsDeleteView,
    NewsListView,
    NewsUpdateView,
    OpportunityCreateView,
    OpportunityDeleteView,
    OpportunityListView,
    OpportunityUpdateView,
    SitePageListView,
    SitePageUpdateView,
    SiteSettingsUpdateView,
    SponsorCreateView,
    SponsorDeleteView,
    SponsorListView,
    SponsorUpdateView,
)

app_name = "content_mgmt"

urlpatterns = [
    # News
    path("management/news/", NewsListView.as_view(), name="news_list"),
    path("management/news/create/", NewsCreateView.as_view(), name="news_create"),
    path("management/news/<uuid:pk>/edit/", NewsUpdateView.as_view(), name="news_edit"),
    path("management/news/<uuid:pk>/delete/", NewsDeleteView.as_view(), name="news_delete"),
    # Documents
    path("management/documents/", DocumentListView.as_view(), name="documents_list"),
    path(
        "management/documents/create/",
        DocumentCreateView.as_view(),
        name="documents_create",
    ),
    path(
        "management/documents/<uuid:pk>/edit/",
        DocumentUpdateView.as_view(),
        name="documents_edit",
    ),
    path(
        "management/documents/<uuid:pk>/delete/",
        DocumentDeleteView.as_view(),
        name="documents_delete",
    ),
    # Media
    path("management/media/", MediaListView.as_view(), name="media_list"),
    path("management/media/create/", MediaCreateView.as_view(), name="media_create"),
    path("management/media/<uuid:pk>/edit/", MediaUpdateView.as_view(), name="media_edit"),
    path("management/media/<uuid:pk>/delete/", MediaDeleteView.as_view(), name="media_delete"),
    # Sponsors
    path("management/sponsors/", SponsorListView.as_view(), name="sponsors_list"),
    path(
        "management/sponsors/create/",
        SponsorCreateView.as_view(),
        name="sponsors_create",
    ),
    path(
        "management/sponsors/<uuid:pk>/edit/",
        SponsorUpdateView.as_view(),
        name="sponsors_edit",
    ),
    path(
        "management/sponsors/<uuid:pk>/delete/",
        SponsorDeleteView.as_view(),
        name="sponsors_delete",
    ),
    # Opportunities
    path(
        "management/opportunities/",
        OpportunityListView.as_view(),
        name="opportunities_list",
    ),
    path(
        "management/opportunities/create/",
        OpportunityCreateView.as_view(),
        name="opportunities_create",
    ),
    path(
        "management/opportunities/<uuid:pk>/edit/",
        OpportunityUpdateView.as_view(),
        name="opportunities_edit",
    ),
    path(
        "management/opportunities/<uuid:pk>/delete/",
        OpportunityDeleteView.as_view(),
        name="opportunities_delete",
    ),
    # Site pages — fixed set, edit only (no create/delete: the slugs are code).
    path("management/pages/", SitePageListView.as_view(), name="pages_list"),
    path("management/pages/<slug:slug>/edit/", SitePageUpdateView.as_view(), name="page_edit"),
    # FAQ
    path("management/faq/", FaqListView.as_view(), name="faq_list"),
    path("management/faq/create/", FaqCreateView.as_view(), name="faq_create"),
    path("management/faq/<uuid:pk>/edit/", FaqUpdateView.as_view(), name="faq_edit"),
    path("management/faq/<uuid:pk>/delete/", FaqDeleteView.as_view(), name="faq_delete"),
    # Site-wide settings — SUPERADMIN only (see SiteSettingsRoleMixin).
    path("management/settings/", SiteSettingsUpdateView.as_view(), name="site_settings"),
]

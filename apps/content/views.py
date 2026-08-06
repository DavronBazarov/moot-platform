from collections import defaultdict
from typing import Any

from django.db.models import QuerySet
from django.utils import timezone
from django.views.generic import DetailView, ListView, TemplateView

from apps.competitions.selectors import get_current_season
from apps.content.models import (
    DocumentType,
    MediaType,
    NewsPost,
    OfficialDocument,
    Opportunity,
    Sponsor,
    SponsorLevel,
)
from apps.content.selectors import (
    active_opportunities,
    active_sponsors,
    public_documents,
    published_media,
    published_news,
)

RULES_DOCUMENT_TYPES = [
    DocumentType.REGULATION,
    DocumentType.COMPETITION_RULES,
    DocumentType.EVALUATION_CRITERIA,
]


class HomeView(TemplateView):
    """TZ FR-PUB-001: bosh sahifa — mavsum holati, muddatlar, yangiliklar, homiylar.

    Wired in ``config/urls.py`` (out of this app's ownership); until that route
    points here, ``home.html`` renders without this context and must degrade
    gracefully.
    """

    template_name = "home.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season = get_current_season()
        context["current_season"] = season
        context["latest_news"] = published_news(limit=3)
        context["upcoming_deadlines"] = (
            season.deadlines.filter(ends_at__gte=timezone.now()).order_by("ends_at")[:5]
            if season
            else []
        )
        context["sponsors"] = active_sponsors()
        return context


class NewsListView(ListView):
    """TZ FR-PUB-003: e'lon qilingan yangiliklar ro'yxati, sahifalangan."""

    template_name = "content/news_list.html"
    context_object_name = "news_list"
    paginate_by = 10

    def get_queryset(self) -> QuerySet[NewsPost]:
        return published_news()


class NewsDetailView(DetailView):
    """TZ FR-PUB-003: bitta yangilik — faqat published bo'lsa ko'rinadi, aks holda 404."""

    template_name = "content/news_detail.html"
    context_object_name = "news"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self) -> QuerySet[NewsPost]:
        return published_news()


class DocumentListView(TemplateView):
    """TZ FR-PUB-002: ochiq rasmiy hujjatlar, turi bo'yicha guruhlangan."""

    template_name = "content/documents.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        grouped: dict[str, list[OfficialDocument]] = defaultdict(list)
        for document in public_documents():
            grouped[document.type].append(document)
        context["document_groups"] = [
            (label, grouped[value]) for value, label in DocumentType.choices if grouped[value]
        ]
        return context


class MediaListView(TemplateView):
    """TZ FR-PUB-004: media bo'limi — foto galereya, video/translyatsiya, press-reliz."""

    template_name = "content/media.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        media_items = list(published_media())
        context["photos"] = [item for item in media_items if item.type == MediaType.PHOTO]
        context["videos"] = [
            item for item in media_items if item.type in (MediaType.VIDEO, MediaType.STREAM)
        ]
        context["press_items"] = [item for item in media_items if item.type == MediaType.PRESS]
        return context


class SponsorListView(TemplateView):
    """TZ FR-PUB-005: homiy va hamkorlar, daraja bo'yicha guruhlangan."""

    template_name = "content/sponsors.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        grouped: dict[str, list[Sponsor]] = defaultdict(list)
        for sponsor in active_sponsors():
            grouped[sponsor.level].append(sponsor)
        context["sponsor_groups"] = [
            (label, grouped[value]) for value, label in SponsorLevel.choices if grouped[value]
        ]
        return context


class OpportunityListView(ListView):
    """TZ FR-PUB-006: g'oliblar uchun imkoniyatlar — faqat axborot sahifasi."""

    template_name = "content/opportunities.html"
    context_object_name = "opportunities"

    def get_queryset(self) -> QuerySet[Opportunity]:
        return active_opportunities()


class AboutView(TemplateView):
    """TZ 15.1: tanlov va tashkilotchi haqida statik sahifa."""

    template_name = "public/about.html"


class ContactView(TemplateView):
    """TZ 15.1: aloqa ma'lumotlari statik sahifa."""

    template_name = "public/contact.html"


class CalendarView(TemplateView):
    """TZ 15.1: joriy mavsum muddatlari jadvali."""

    template_name = "public/calendar.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season = get_current_season()
        context["current_season"] = season
        context["deadlines"] = season.deadlines.order_by("ends_at") if season else []
        return context


class RulesView(TemplateView):
    """TZ 15.1: Nizom, tanlov reglamenti va baholash mezonlari."""

    template_name = "public/rules.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["documents"] = public_documents().filter(type__in=RULES_DOCUMENT_TYPES)
        return context

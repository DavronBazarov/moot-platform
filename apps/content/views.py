from collections import Counter
from typing import Any

from django.db.models import Case, F, IntegerField, QuerySet, Value, When
from django.utils import timezone
from django.views.generic import DetailView, ListView, TemplateView

from apps.competitions.selectors import get_current_season
from apps.content.models import (
    DocumentType,
    FaqItem,
    MediaType,
    NewsPost,
    Opportunity,
    SitePage,
    SitePageSlug,
)
from apps.content.selectors import (
    active_opportunities,
    active_sponsors_by_level,
    public_documents,
    published_media,
    published_news,
)

RULES_DOCUMENT_TYPES = [
    DocumentType.REGULATION,
    DocumentType.COMPETITION_RULES,
    DocumentType.EVALUATION_CRITERIA,
]

# `/documents/` filtr chiplari shundan ko'p hujjat bo'lgandagina chiqadi — undan
# kam bo'lsa har chip bitta yolg'iz kartaga olib borardi.
DOCUMENT_FILTER_THRESHOLD = 6


def site_page(slug: str) -> SitePage:
    """Belgilangan sahifa matni, hech qachon `None` emas.

    Marshrut kodda qat'iy (`SitePageSlug`), ya'ni sahifa navigatsiyada doim
    turadi. Shu sabab yozuv topilmasa yoki e'lon qilinmagan bo'lsa 404 emas,
    saqlanmagan bo'sh nusxa qaytadi: sarlavha o'rniga sahifaning rasmiy nomi
    ko'rinadi, tanasi esa bo'sh qoladi va shablon uni yashiradi.
    """
    page = SitePage.objects.filter(slug=slug, is_published=True).first()
    if page is not None:
        return page
    return SitePage(slug=slug, title_uz=str(SitePageSlug(slug).label))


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
        context["sponsor_groups"] = active_sponsors_by_level()
        context["hero"] = site_page(SitePageSlug.HOME_HERO)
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
    """TZ FR-PUB-002: ochiq rasmiy hujjatlar — bitta tekis grid.

    Turi bo'yicha guruhlash olib tashlandi: har turda odatda bitta hujjat
    bo'lgani uchun har guruhning gridi bitta karta bilan qolar va sahifa keng
    ekranda ro'yxatdek ko'rinardi. Tur endi kartadagi nishonda, tartib esa shu
    yerda `DocumentType.choices` ketma-ketligi bo'yicha saqlanadi (Nizom →
    Qoidalar → Mezonlar → Taqvim → Boshqa), tur ichida yangi hujjat birinchi.
    """

    template_name = "content/documents.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        type_rank = Case(
            *[
                When(type=value, then=Value(rank))
                for rank, (value, _label) in enumerate(DocumentType.choices)
            ],
            default=Value(len(DocumentType.choices)),
            output_field=IntegerField(),
        )
        # `Meta.ordering` DESC da sanasiz hujjatni birinchi qo'yadi — oxirida tursin.
        documents = (
            public_documents()
            .annotate(type_rank=type_rank)
            .order_by("type_rank", F("published_at").desc(nulls_last=True))
        )
        counts = Counter(documents.values_list("type", flat=True))
        total = sum(counts.values())
        selected_type = self.request.GET.get("type", "")
        if selected_type not in counts:
            selected_type = ""
        context["documents"] = documents.filter(type=selected_type) if selected_type else documents
        context["total_documents"] = total
        context["selected_type"] = selected_type
        context["show_type_filter"] = total > DOCUMENT_FILTER_THRESHOLD and len(counts) > 1
        context["document_filters"] = [
            {"value": value, "label": label, "count": counts[value]}
            for value, label in DocumentType.choices
            if counts[value]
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
        context["sponsor_groups"] = active_sponsors_by_level()
        return context


class OpportunityListView(ListView):
    """TZ FR-PUB-006: g'oliblar uchun imkoniyatlar — faqat axborot sahifasi."""

    template_name = "content/opportunities.html"
    context_object_name = "opportunities"

    def get_queryset(self) -> QuerySet[Opportunity]:
        return active_opportunities()


class SitePageView(TemplateView):
    """Matni administrator tomonidan tahrirlanadigan statik sahifa.

    Ilgari bu matnlar shablon ichida yozilgan va faqat `.po` orqali tarjima
    qilingan edi — ya'ni bitta abzatsni tuzatish uchun ham deploy kerak bo'lardi.
    """

    page_slug: str = ""

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["page"] = site_page(self.page_slug)
        return context


class AboutView(SitePageView):
    """TZ 15.1: tanlov va tashkilotchi haqida."""

    template_name = "public/about.html"
    page_slug = SitePageSlug.ABOUT


class ContactView(SitePageView):
    """TZ 15.1: aloqa ma'lumotlari.

    Tashkilotchi nomi, email va manzil sahifa matnida emas, `SiteSetting` da —
    ular footer va bosh sahifada ham ishlatiladi, ya'ni bitta joydan boshqariladi
    (`apps.content.context_processors.site_settings`).
    """

    template_name = "public/contact.html"
    page_slug = SitePageSlug.CONTACT


class FaqView(SitePageView):
    """Ko'p so'raladigan savollar — sahifa kirish matni + savol-javob ro'yxati."""

    template_name = "public/faq.html"
    page_slug = SitePageSlug.FAQ

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["faq_items"] = FaqItem.objects.filter(is_active=True)
        return context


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

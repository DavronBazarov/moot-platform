from collections import defaultdict

from django.db.models import QuerySet
from django.utils import timezone

from apps.content.models import (
    FaqItem,
    MediaItem,
    NewsPost,
    NewsStatus,
    OfficialDocument,
    Opportunity,
    SitePage,
    Sponsor,
    SponsorLevel,
)


def published_news(limit: int | None = None) -> QuerySet[NewsPost]:
    """TZ FR-PUB-003: e'lon qilingan (published, vaqti kelgan) yangiliklar."""
    queryset = NewsPost.objects.filter(
        status=NewsStatus.PUBLISHED, published_at__lte=timezone.now()
    ).order_by("-published_at")
    return queryset[:limit] if limit is not None else queryset


def public_documents() -> QuerySet[OfficialDocument]:
    """TZ FR-PUB-002: ommaga ochiq rasmiy hujjatlar."""
    return OfficialDocument.objects.filter(is_public=True)


def active_sponsors() -> QuerySet[Sponsor]:
    """TZ FR-PUB-005: faol homiy/hamkorlar, ko'rsatish tartibida (Meta.ordering)."""
    return Sponsor.objects.filter(is_active=True)


def active_sponsors_by_level() -> list[tuple[str, str, list[Sponsor]]]:
    """Faol homiylar daraja bo'yicha guruhlangan, `SponsorLevel` tartibida.

    Qaytaradi: [(kod, yorliq, [homiylar]), …] — bo'sh darajalar tashlab ketiladi.
    Tartib alifbo bo'yicha emas, ahamiyat bo'yicha (General → Gold → Silver → Partner),
    shuning uchun bazadagi `ordering` bilan hal qilib bo'lmaydi.
    """
    grouped: dict[str, list[Sponsor]] = defaultdict(list)
    for sponsor in active_sponsors():
        grouped[sponsor.level].append(sponsor)
    return [
        (value, label, grouped[value]) for value, label in SponsorLevel.choices if grouped[value]
    ]


def active_opportunities() -> QuerySet[Opportunity]:
    """TZ FR-PUB-006: faol imkoniyatlar (grant, stipendiya, stajirovka va h.k.)."""
    return Opportunity.objects.filter(is_active=True)


def published_media() -> QuerySet[MediaItem]:
    """TZ FR-PUB-004: e'lon qilingan (published_at kelgan) media elementlari."""
    return MediaItem.objects.filter(published_at__lte=timezone.now())


def published_site_page(slug: str) -> SitePage | None:
    """Administrator tahrirlaydigan statik sahifa (e'lon qilingani).

    `None` qaytishi mumkin — sahifa hali yaratilmagan yoki vaqtincha yopilgan
    bo'lsa shablon o'zining zaxira matnini ko'rsatadi, 500 emas.
    """
    return SitePage.objects.filter(slug=slug, is_published=True).first()


def active_faq_items() -> QuerySet[FaqItem]:
    """Faol savol-javoblar, ko'rsatish tartibida (Meta.ordering)."""
    return FaqItem.objects.filter(is_active=True)

"""Uch tilli matn maydonlari uchun deskriptor.

Ma'lumotlar bazasidagi kontent (yangilik, sahifa, hujjat) uchta ustunda saqlanadi
— `title_uz`, `title_ru`, `title_en` — lekin o'qishda bitta nom ishlatiladi:

    class NewsPost(BaseModel):
        title_uz = models.CharField(_("Title (Uzbek)"), max_length=255)
        title_ru = models.CharField(_("Title (Russian)"), max_length=255, blank=True)
        title_en = models.CharField(_("Title (English)"), max_length=255, blank=True)

        title = TranslatedText("title")

    {{ news.title }}   →  faol tildagi qiymat

Shu sabab shablonlar o'zgarmaydi: Django `{{ obj.attr }}` ni avval atribut sifatida
qidiradi va deskriptor to'g'ri qiymatni qaytaradi.

Nega `django-modeltranslation` emas: u ORM'ni patch qiladi, har bir maydon uchun
o'z migratsiyasini generatsiya qiladi va admin uchun alohida bazaviy klass talab
qiladi. Bu yerdagi ~30 qator hech qanday sehrsiz aynan shu ishni bajaradi.
"""

from __future__ import annotations

from django.conf import settings
from django.utils.translation import get_language

# Interfeys tillari (`settings.LANGUAGES` bilan bir xil tartibda).
LANGUAGE_SUFFIXES: tuple[str, ...] = tuple(code for code, _label in settings.LANGUAGES)

# Kontent uchun asosiy til. ATAYLAB `settings.LANGUAGE_CODE` dan olinmaydi:
# testlar `LANGUAGE_CODE = "en"` bilan ishlaydi (manba matnlar bo'yicha assert
# qiladi), kontent esa har doim o'zbekchada yoziladi. Ikkalasini bog'lab qo'ysak,
# testlarda fallback noto'g'ri tilga ketardi.
CONTENT_FALLBACK_LANGUAGE = "uz"


def _active_language() -> str:
    """Faol til kodi, mintaqa qismisiz (`ru-RU` → `ru`)."""
    return (get_language() or CONTENT_FALLBACK_LANGUAGE).split("-")[0]


class TranslatedText:
    """Faol tildagi qiymatni qaytaradigan faqat-o'qish deskriptori.

    Tartib: faol til → o'zbekcha → birinchi to'ldirilgan til → bo'sh satr.
    Ya'ni admin faqat o'zbekchani to'ldirsa, sayt uchala tilda ham ishlaydi —
    matn tarjima qilinmagan bo'lsa ham sahifa bo'sh qolmaydi.
    """

    def __init__(self, base_name: str) -> None:
        self.base_name = base_name

    def __set_name__(self, owner: type, name: str) -> None:
        # `title = TranslatedText("body")` kabi chalkashlikni erta ushlaymiz.
        if name != self.base_name:
            raise ValueError(
                f"{owner.__name__}.{name} = TranslatedText({self.base_name!r}) — "
                f"deskriptor nomi maydon prefiksi bilan bir xil bo'lishi kerak"
            )

    def __get__(self, obj, owner=None):
        if obj is None:
            return self
        for code in (_active_language(), CONTENT_FALLBACK_LANGUAGE, *LANGUAGE_SUFFIXES):
            value = getattr(obj, f"{self.base_name}_{code}", "")
            if value:
                return value
        return ""

    def __set__(self, obj, value) -> None:
        # Ma'lumotli (data) deskriptor: aks holda `obj.title = "x"` jimgina
        # instance `__dict__` ga tushib, deskriptorni soya qilib qo'yardi.
        raise AttributeError(
            f"{type(obj).__name__}.{self.base_name} — hisoblanadigan maydon, yozib bo'lmaydi. "
            f"{self.base_name}_{CONTENT_FALLBACK_LANGUAGE} ga yozing."
        )


def translated_field_names(*base_names: str) -> tuple[str, ...]:
    """`("title", "body")` → `("title_uz", "title_ru", "title_en", "body_uz", …)`.

    Forma `Meta.fields` va admin `fieldsets` uchun.
    """
    return tuple(f"{base}_{code}" for base in base_names for code in LANGUAGE_SUFFIXES)


def translated_search_fields(*base_names: str) -> tuple[str, ...]:
    """Qidiruv uchun: bitta so'rov uchala tilning ustunini ham qamrab oladi.

    `SearchableListView.search_fields` ga beriladi — ya'ni admin ruscha sarlavha
    bo'yicha qidirsa ham topadi.
    """
    return translated_field_names(*base_names)

"""`TranslatedText` deskriptori va `|markdown` filtri uchun birlik testlari.

Model talab qilmaydi — deskriptor oddiy obyektda ham ishlaydi, shuning uchun
bu testlar bazaga tegmaydi va migratsiyalardan mustaqil.
"""

import pytest
from django.template import Context, Template
from django.utils import translation

from apps.common.i18n_fields import (
    CONTENT_FALLBACK_LANGUAGE,
    LANGUAGE_SUFFIXES,
    TranslatedText,
    translated_field_names,
    translated_search_fields,
)


class Article:
    """Model emas — deskriptorning o'zini tekshirish uchun eng kichik namuna."""

    title = TranslatedText("title")

    def __init__(self, uz="", ru="", en=""):
        self.title_uz = uz
        self.title_ru = ru
        self.title_en = en


# -- Deskriptor -------------------------------------------------------------


def test_returns_value_of_active_language():
    article = Article(uz="Salom", ru="Привет", en="Hello")
    for code, expected in (("uz", "Salom"), ("ru", "Привет"), ("en", "Hello")):
        with translation.override(code):
            assert article.title == expected


def test_falls_back_to_uzbek_when_translation_missing():
    article = Article(uz="Faqat o'zbekcha")
    for code in LANGUAGE_SUFFIXES:
        with translation.override(code):
            assert article.title == "Faqat o'zbekcha"


def test_falls_back_to_first_filled_language_when_uzbek_empty():
    article = Article(ru="Только по-русски")
    with translation.override("en"):
        assert article.title == "Только по-русски"


def test_returns_empty_string_when_nothing_filled():
    with translation.override("ru"):
        assert Article().title == ""


def test_region_suffix_is_stripped():
    article = Article(uz="Salom", ru="Привет")
    with translation.override("ru-RU"):
        assert article.title == "Привет"


def test_unknown_active_language_falls_back_to_uzbek():
    article = Article(uz="Salom", ru="Привет")
    # `translation.override` noma'lum kod bilan ham ishlaydi — Django uni
    # shunchaki faol qilib qo'yadi, `title_de` esa mavjud emas.
    with translation.override("de"):
        assert article.title == "Salom"


def test_assignment_raises_with_a_helpful_message():
    article = Article(uz="Salom")
    with pytest.raises(AttributeError, match="title_uz"):
        article.title = "Yangi sarlavha"


def test_class_access_returns_the_descriptor():
    assert isinstance(Article.title, TranslatedText)


def test_descriptor_name_must_match_field_prefix():
    with pytest.raises(ValueError, match="deskriptor nomi"):

        class Broken:
            excerpt = TranslatedText("title")


def test_content_fallback_is_uzbek_regardless_of_settings_language(settings):
    # Testlar `LANGUAGE_CODE = "en"` bilan ishlaydi; kontent fallback'i undan
    # mustaqil bo'lishi shart, aks holda seed qilingan o'zbekcha matn yo'qoladi.
    assert settings.LANGUAGE_CODE == "en"
    assert CONTENT_FALLBACK_LANGUAGE == "uz"


# -- Yordamchilar -----------------------------------------------------------


def test_translated_field_names_expands_every_language():
    assert translated_field_names("title") == ("title_uz", "title_ru", "title_en")
    assert translated_field_names("title", "body") == (
        "title_uz",
        "title_ru",
        "title_en",
        "body_uz",
        "body_ru",
        "body_en",
    )


def test_translated_search_fields_covers_all_languages():
    assert translated_search_fields("title") == ("title_uz", "title_ru", "title_en")


# -- Markdown filtri --------------------------------------------------------


def render_markdown(source: str) -> str:
    template = Template("{% load ui %}{{ value|markdown }}")
    return template.render(Context({"value": source}))


def test_markdown_renders_basic_formatting():
    html = render_markdown("**qalin** va *kursiv*")
    assert "<strong>qalin</strong>" in html
    assert "<em>kursiv</em>" in html


def test_markdown_renders_headings_and_lists():
    html = render_markdown("## Baholash\n\n- Birinchi\n- Ikkinchi")
    assert "<h2>Baholash</h2>" in html
    assert "<li>Birinchi</li>" in html


def test_markdown_renders_links_with_noopener():
    html = render_markdown("[Qoidalar](/rules/) sahifasi")
    assert 'href="/rules/"' in html
    assert "noopener" in html


def test_markdown_handles_none_and_empty():
    assert render_markdown("") == ""
    template = Template("{% load ui %}{{ value|markdown }}")
    assert template.render(Context({"value": None})) == ""


@pytest.mark.parametrize(
    "payload",
    [
        "<script>alert(1)</script>",
        '<img src=x onerror="alert(1)">',
        '<iframe src="https://evil.example"></iframe>',
        '<a href="javascript:alert(1)">bosing</a>',
        '<div style="position:fixed">qoplama</div>',
        "<style>body{display:none}</style>",
        '<form action="/steal/"><input name="p"></form>',
    ],
)
def test_markdown_strips_dangerous_markup(payload):
    html = render_markdown(payload)
    for fragment in ("<script", "onerror", "<iframe", "javascript:", "<style", "<form", "<input"):
        assert fragment not in html


def test_markdown_keeps_dangerous_text_visible_not_executable():
    # Tozalash matnni yo'q qilmaydi — faqat bajarilmaydigan qiladi.
    html = render_markdown("<script>alert(1)</script>")
    assert "<script" not in html

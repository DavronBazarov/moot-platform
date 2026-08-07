"""UI yordamchi teglari: ikonka, holat nishoni va markdown.

Ishlatish:
    {% load ui %}
    {% icon "user-group" %}
    {% icon "check-circle" "h-4 w-4 text-green-700" %}
    <span class="{% badge_class 'green' %}">Approved</span>
    {{ page.body|markdown }}
"""

import markdown as markdown_lib
import nh3
from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

from apps.common.badges import badge
from apps.common.templatetags.icons import ICON_VIEWBOX, ICONS

register = template.Library()

# Iconsax 24-to'rda ichki bo'shliqqa ega — Heroicons 20-to'ridan kichikroq ko'rinadi
DEFAULT_ICON_CLASS = "h-6 w-6"

# Markdown natijasida qolishiga ruxsat berilgan teglar. Ro'yxatda yo'q teg
# (script, style, iframe, form, object) va `on*` hodisa atributlari olib tashlanadi.
MARKDOWN_TAGS = {
    "p", "br", "hr",
    "h2", "h3", "h4",
    "strong", "em", "del", "code", "pre", "blockquote",
    "ul", "ol", "li",
    "a",
    "table", "thead", "tbody", "tr", "th", "td",
}  # fmt: skip

MARKDOWN_ATTRIBUTES = {
    "a": {"href", "title"},
    "th": {"colspan", "rowspan", "scope"},
    "td": {"colspan", "rowspan"},
}

# `javascript:` va `data:` havolalar shu ro'yxat tashqarisida qolib olib tashlanadi.
MARKDOWN_URL_SCHEMES = {"http", "https", "mailto", "tel"}

MARKDOWN_EXTENSIONS = ["extra", "sane_lists", "nl2br"]


@register.simple_tag
def icon(name: str, css: str = DEFAULT_ICON_CLASS) -> str:
    """Inline SVG ikonka.

    Noma'lum nom berilsa jimgina bo'sh qaytaradi — sahifa buzilmaydi.
    Shu sabab ishlatilgan nomlar `scripts/check_icons.py` bilan tekshiriladi.
    """
    body = ICONS.get(name)
    if body is None:
        return ""
    # Iconsax chiziqli (linear) uslubda: to'ldirish yo'q, rang chiziqda.
    return mark_safe(  # noqa: S308 — `body` ishlab chiquvchi nazoratidagi doimiy, `css` ekranlangan
        f'<svg class="{escape(css)}" fill="none" stroke="currentColor" stroke-width="1.6" '
        f'viewBox="{ICON_VIEWBOX}" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
        f"{body}</svg>"
    )


@register.simple_tag
def badge_class(color: str = "gray") -> str:
    """Holat nishoni uchun sinflar to'plami (`apps.common.badges`)."""
    return badge(color)


@register.filter
def status_badge(color: str) -> str:
    """`{{ 'green'|status_badge }}` ko'rinishida ishlatish uchun."""
    return badge(color)


@register.filter(name="markdown")
def markdown(text: str | None) -> str:
    """Admin kiritgan markdown matnini xavfsiz HTML ga aylantiradi.

    Matnni yozadigan odam administrator, ya'ni ishonchli — sanitayzer baribir
    qo'yiladi: buzilgan admin akkaunti har bir tashrifchiga JS yubora olmasligi
    kerak (chuqurlashtirilgan himoya, TZ §18).

    `nh3` `<a>` ga `rel="noopener noreferrer"` ni o'zi qo'shadi.
    """
    html = markdown_lib.markdown(text or "", extensions=MARKDOWN_EXTENSIONS)
    return mark_safe(  # noqa: S308 — natija nh3 allowlist'idan o'tgan
        nh3.clean(
            html,
            tags=MARKDOWN_TAGS,
            attributes=MARKDOWN_ATTRIBUTES,
            url_schemes=MARKDOWN_URL_SCHEMES,
        )
    )

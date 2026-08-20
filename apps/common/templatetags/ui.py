"""UI yordamchi teglari: ikonka, holat nishoni va markdown.

Ishlatish:
    {% load ui %}
    {% icon "user-group" %}
    {% icon "check-circle" "h-4 w-4 text-green-700" %}
    <span class="{% badge_class 'green' %}">Approved</span>
    {{ team.phone|uz_phone }}
    {{ page.body|markdown }}
"""

import markdown as markdown_lib
import nh3
from django import template
from django.urls import reverse
from django.utils.html import escape
from django.utils.safestring import mark_safe
from django.utils.translation import get_language
from django.utils.translation import gettext as _

from apps.common.badges import badge
from apps.common.phone import format_uz_phone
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


@register.simple_tag(takes_context=True)
def edit_link(context, url_name: str, *args, label: str = "") -> str:
    """Ochiq sahifada administratorga ko'rinadigan "Tahrirlash" qalamchasi.

        {% edit_link 'content_mgmt:news_edit' news.pk %}

    Joriy til `?lang=` bilan uzatiladi: `/ru/about/` da bosilsa, forma darhol
    rus tilidagi maydonni ochadi. 3 tilli tahrirlashni ishlaydigan qiladigan
    asosiy detal shu — noto'g'ri matnni ko'rgan joyingizdan o'sha tilning
    maydoniga tushasiz.

    Ko'rinish himoya EMAS (TZ §18.2) — nishon view `RoleRequiredMixin` bilan
    qo'riqlangan. Bu shunchaki qulaylik.

    ⚠️ Faqat ochiq kontent sahifalarida ishlatiladi. Hakamga ko'rinadigan
    sahifalarda (judges/, oral_rounds/, written_evaluations/, memorandums/)
    hech qachon — anonimlik chegarasi (TZ §18.3).
    """
    user = getattr(context.get("request"), "user", None)
    if user is None or not user.is_authenticated or not user.is_management_staff:
        return ""

    url = reverse(url_name, args=args)
    language = get_language()
    if language:
        url = f"{url}?lang={language}"

    text = label or _("Edit")
    return mark_safe(  # noqa: S308 — `url` reverse'dan, matn ekranlangan
        f'<a href="{escape(url)}" class="btn-edit-inline" data-edit-link>'
        f"{icon('pencil-alt', 'h-4 w-4')}{escape(text)}</a>"
    )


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


@register.filter
def uz_phone(value: str | None) -> str:
    """`+998901234567` → `+998 90 123 45 67`.

    Bazada raqam doim bitta ko'rinishda saqlanadi; odam o'qishi uchun esa
    bo'lingan holda ko'rsatiladi. Bu filtr `Team.phone` va `Coach.phone`
    endi normallashgan holda saqlanishi bilan birga keladi — usiz detal
    sahifalarida `+998712000000` bo'lib chiqardi.
    """
    return format_uz_phone(value)

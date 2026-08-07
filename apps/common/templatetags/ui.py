"""UI yordamchi teglari: ikonka va holat nishoni.

Ishlatish:
    {% load ui %}
    {% icon "user-group" %}
    {% icon "check-circle" "h-4 w-4 text-green-700" %}
    <span class="{% badge_class 'green' %}">Approved</span>
"""

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

from apps.common.badges import badge
from apps.common.templatetags.icons import ICON_VIEWBOX, ICONS

register = template.Library()

DEFAULT_ICON_CLASS = "h-5 w-5"


@register.simple_tag
def icon(name: str, css: str = DEFAULT_ICON_CLASS) -> str:
    """Inline SVG ikonka.

    Noma'lum nom berilsa jimgina bo'sh qaytaradi — sahifa buzilmaydi.
    Shu sabab ishlatilgan nomlar `scripts/check_icons.py` bilan tekshiriladi.
    """
    body = ICONS.get(name)
    if body is None:
        return ""
    return mark_safe(  # noqa: S308 — `body` ishlab chiquvchi nazoratidagi doimiy, `css` ekranlangan
        f'<svg class="{escape(css)}" fill="currentColor" viewBox="{ICON_VIEWBOX}" '
        f'xmlns="http://www.w3.org/2000/svg" aria-hidden="true">{body}</svg>'
    )


@register.simple_tag
def badge_class(color: str = "gray") -> str:
    """Holat nishoni uchun sinflar to'plami (`apps.common.badges`)."""
    return badge(color)


@register.filter
def status_badge(color: str) -> str:
    """`{{ 'green'|status_badge }}` ko'rinishida ishlatish uchun."""
    return badge(color)

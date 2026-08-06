"""UI yordamchi teglari: ikonka va holat nishoni.

Ishlatish:
    {% load ui %}
    {% icon "user-group" %}
    {% icon "check-circle" "h-4 w-4 text-green-600" %}
    <span class="{% badge_class 'green' %}">Approved</span>
"""

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

from apps.common.templatetags.icons import ICONS

register = template.Library()

DEFAULT_ICON_CLASS = "h-5 w-5"

# Flowbite uslubidagi nishon (badge) ranglari
BADGE_CLASSES = {
    "gray": "bg-gray-100 text-gray-800",
    "primary": "bg-primary-100 text-primary-800",
    "green": "bg-green-100 text-green-800",
    "red": "bg-red-100 text-red-800",
    "amber": "bg-amber-100 text-amber-800",
    "blue": "bg-blue-100 text-blue-800",
    "purple": "bg-purple-100 text-purple-800",
}
BADGE_BASE = "inline-flex items-center rounded px-2.5 py-0.5 text-xs font-medium"


@register.simple_tag
def icon(name: str, css: str = DEFAULT_ICON_CLASS) -> str:
    """Inline SVG ikonka (Heroicons v1 solid, 20x20).

    Noma'lum nom berilsa jimgina bo'sh qaytaradi — sahifa buzilmaydi.
    """
    body = ICONS.get(name)
    if body is None:
        return ""
    return mark_safe(  # noqa: S308 — `body` ishlab chiquvchi nazoratidagi doimiy, `css` ekranlangan
        f'<svg class="{escape(css)}" fill="currentColor" viewBox="0 0 20 20" '
        f'xmlns="http://www.w3.org/2000/svg" aria-hidden="true">{body}</svg>'
    )


@register.simple_tag
def badge_class(color: str = "gray") -> str:
    """Holat nishoni uchun sinflar to'plami."""
    return f"{BADGE_BASE} {BADGE_CLASSES.get(color, BADGE_CLASSES['gray'])}"


@register.filter
def status_badge(color: str) -> str:
    """`{{ 'green'|status_badge }}` ko'rinishida ishlatish uchun."""
    return badge_class(color)

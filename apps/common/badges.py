"""Holat nishonlari (badge) uchun yagona palitra.

Ko'rinish `static/src/input.css` bilan muvofiqlangan. Bu yerdan ham
`{% badge_class %}` tegi (`apps/common/templatetags/ui.py`), ham view'lardagi
holat lug'atlari foydalanadi — shu tufayli ikkalasi bir xil ko'rinadi.

To'ldirish ranglari (#07BD74, #FACC15, #F75555) oq fonda matn uchun yetarli
kontrast bermaydi, shuning uchun yorliq matni har doim 800-pog'onada:
masalan #E1F7EE fonda #045E3A = 7.03:1 (WCAG AA).
"""

BADGE_BASE = "inline-flex items-center rounded-badge px-2.5 py-1 text-xs font-semibold"

BADGE_COLORS = {
    "gray": "bg-gray-100 text-gray-800",
    "primary": "bg-primary-100 text-primary-800",
    "green": "bg-green-100 text-green-800",
    "red": "bg-red-100 text-red-800",
    "amber": "bg-amber-100 text-amber-800",
    # `blue` va `purple` — eski nomlar; tizimda ikkita rang oilasi bor,
    # shuning uchun ular rang bo'yicha eng yaqiniga yo'naltiriladi:
    # primary endi siyohrang (#4A1A8C), secondary — ko'k-yashil (#17798B).
    "blue": "bg-secondary-100 text-secondary-800",
    "purple": "bg-primary-100 text-primary-800",
}

DEFAULT_COLOR = "gray"


def badge(color: str = DEFAULT_COLOR) -> str:
    """Nishonning to'liq sinf satri (asos + rang)."""
    return f"{BADGE_BASE} {BADGE_COLORS.get(color, BADGE_COLORS[DEFAULT_COLOR])}"

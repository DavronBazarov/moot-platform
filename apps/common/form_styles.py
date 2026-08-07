"""Forma vidjetlarining uslubi.

Bu yerda faqat **sinf nomlari** turadi — ularning ko'rinishi
`static/src/input.css` dagi komponent qatlamida ta'riflangan
(`.input`, `.input-checkbox`, …). Shuning uchun forma maydonlarining
ko'rinishini o'zgartirish uchun shu faylga emas, CSS'ga qaraladi.

Barcha app'lar shu yerdan import qiladi — sinflarni app ichida qayta e'lon qilmang.
"""

from django.forms import CheckboxInput, CheckboxSelectMultiple, FileInput, RadioSelect, Select

INPUT_CLASSES = "input"
TEXTAREA_CLASSES = "input"
SELECT_CLASSES = "input"
CHECKBOX_CLASSES = "input-checkbox"
RADIO_CLASSES = "input-radio"
FILE_INPUT_CLASSES = "input-file"


def style_fields(fields) -> None:
    """Har bir vidjetga turiga mos sinfni qo'yadi (mavjud `class` ustunroq)."""
    for field in fields.values():
        widget = field.widget
        if isinstance(widget, CheckboxInput | CheckboxSelectMultiple):
            widget.attrs.setdefault("class", CHECKBOX_CLASSES)
        elif isinstance(widget, RadioSelect):
            widget.attrs.setdefault("class", RADIO_CLASSES)
        elif isinstance(widget, FileInput):
            widget.attrs.setdefault("class", FILE_INPUT_CLASSES)
        elif isinstance(widget, Select):
            widget.attrs.setdefault("class", SELECT_CLASSES)
        else:
            widget.attrs.setdefault("class", INPUT_CLASSES)

"""Forma vidjetlarining yagona uslubi (Flowbite ko'rinishi).

Barcha app'lar shu yerdan import qiladi — uslubni bir joyda o'zgartirsak,
butun platformadagi formalar birdaniga yangilanadi. Sinflarni app ichida
qayta e'lon qilmang.
"""

from django.forms import CheckboxInput, CheckboxSelectMultiple, FileInput, RadioSelect, Select

INPUT_CLASSES = (
    "block w-full rounded-lg border border-gray-300 bg-gray-50 p-2.5 text-sm text-gray-900 "
    "placeholder-gray-400 focus:border-primary-500 focus:ring-primary-500"
)
TEXTAREA_CLASSES = INPUT_CLASSES
SELECT_CLASSES = INPUT_CLASSES
CHECKBOX_CLASSES = (
    "h-4 w-4 rounded border-gray-300 bg-gray-50 text-primary-600 "
    "focus:ring-2 focus:ring-primary-300"
)
RADIO_CLASSES = (
    "h-4 w-4 border-gray-300 bg-gray-50 text-primary-600 focus:ring-2 focus:ring-primary-300"
)
FILE_INPUT_CLASSES = (
    "block w-full cursor-pointer rounded-lg border border-gray-300 bg-gray-50 text-sm "
    "text-gray-900 file:mr-4 file:border-0 file:bg-gray-100 file:px-4 file:py-2.5 "
    "file:text-sm file:font-medium file:text-gray-700 hover:file:bg-gray-200"
)


def style_fields(fields) -> None:
    """Har bir vidjetga turiga mos sinflarni qo'yadi (mavjud `class` ustunroq)."""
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

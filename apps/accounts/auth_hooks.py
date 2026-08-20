"""django-axes uchun foydalanuvchi nomini normallashtiruvchi hook.

axes bloklashni forma maydonining XOM qiymati bo'yicha hisoblaydi. Telefonni
o'nlab ko'rinishda yozish mumkin, shuning uchun normallashtirmasa hujumchi
`901234567`, `+998901234567`, `998 90 123 45 67`, `+998-90-123-45-67` … har
biriga 5 tadan urinib bitta akkauntga o'nlab urinish qilardi. Email davrida
bu muammo yo'q edi (email format-variantsiz).

Imzo `axes/helpers.py` bilan bir xil: `AXES_USERNAME_CALLABLE(request, credentials)`.
"""

from django.core.exceptions import ValidationError

from apps.common.phone import normalize_uz_phone


def axes_username(request, credentials=None):
    raw = (credentials or {}).get("username") or ""
    if not raw:
        data = getattr(request, "data", None) or getattr(request, "POST", {})
        raw = data.get("username", "") or ""
    try:
        return normalize_uz_phone(raw)
    except ValidationError:
        # Xato formatdagi qiymat ham hisobga olinsin — bo'sh username bilan
        # yozilsa blokirovka amalda ishlamay qoladi.
        return str(raw).strip()[:150]

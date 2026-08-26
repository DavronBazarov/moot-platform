"""django-axes uchun foydalanuvchi nomini normallashtiruvchi hook.

axes bloklashni forma maydonining XOM qiymati bo'yicha hisoblaydi. Email
manzilini registrni o'zgartirib yozish mumkin, shuning uchun normallashtirmasa
hujumchi `alice@x.uz`, `Alice@x.uz`, `ALICE@X.UZ`, `  alice@x.uz  ` … har
biriga 5 tadan urinib bitta akkauntga o'nlab urinish qilardi. Registr esa
erkin o'zgaradi, ya'ni urinishlar soni amalda cheklanmagan bo'lardi.

Imzo `axes/helpers.py` bilan bir xil: `AXES_USERNAME_CALLABLE(request, credentials)`.
"""

from django.core.exceptions import ValidationError

from apps.common.email import normalize_email


def axes_username(request, credentials=None):
    raw = (credentials or {}).get("username") or ""
    if not raw:
        data = getattr(request, "data", None) or getattr(request, "POST", {})
        raw = data.get("username", "") or ""
    try:
        return normalize_email(raw)
    except ValidationError:
        # Xato formatdagi qiymat ham hisobga olinsin — bo'sh username bilan
        # yozilsa blokirovka amalda ishlamay qoladi. `.lower()` MAJBURIY:
        # aks holda "NOT-AN-EMAIL" va "not-an-email" ikki xil kalit bo'lardi.
        return str(raw).strip().lower()[:150]

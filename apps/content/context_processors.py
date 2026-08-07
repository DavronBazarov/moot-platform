"""Sayt sozlamalarini har bir shablonga uzatadi.

Altbilim (footer) har sahifada tashkilotchi nomini, aloqa ma'lumotini va
ijtimoiy havolalarni ko'rsatadi. `SiteSetting.load()` natijasi keshlanadi,
shuning uchun bu kontekst protsessori odatda birorta ham DB so'rovi
qo'shmaydi; yozuv umuman bo'lmasa saqlanmagan bo'sh nusxa qaytadi va sahifa
baribir chiziladi.
"""

from apps.content.models import SiteSetting


def site_settings(request):
    return {"site_settings": SiteSetting.load()}

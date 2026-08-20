"""`EmailLog` jadvalini o'chiradi — loyihada email butunlay yo'q.

Bu migratsiya ma'lumot yo'qotadi va teskari yurishda (`migrate notifications
0001`) jadval bo'sh holda qayta yaratiladi: jurnal qatorlari qaytmaydi.
Loyiha hali ishga tushirilmagan, baza qaytadan seed qilinadi, shuning uchun
zaxira olish talab qilinmaydi.

`EmailStatus` — `TextChoices`, jadval emas; u `choices` ichida qolgan, DeleteModel
bilan birga yo'qoladi.
"""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("notifications", "0001_initial"),
    ]

    operations = [
        migrations.DeleteModel(name="EmailLog"),
    ]

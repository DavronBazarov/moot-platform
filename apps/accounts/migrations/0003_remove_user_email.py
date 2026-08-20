"""User.email va email_verified_at ni o'chirish — 2-qadam.

Email loyihadan BUTUNLAY olib tashlanadi (identifikator endi telefon).

Teskari yurish: `RemoveField("email")` ning teskarisi ustunni darhol
`unique=True` bilan qaytaradi, ya'ni bo'sh bo'lmagan bazada teskari migratsiya
IntegrityError beradi. Bu bilib turib qabul qilingan — loyiha ishga
tushirilmagan, orqaga qaytish stsenariysi bazani tozalashdan iborat.
"""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_user_phone"),
    ]

    operations = [
        migrations.RemoveField(model_name="user", name="email"),
        migrations.RemoveField(model_name="user", name="email_verified_at"),
    ]

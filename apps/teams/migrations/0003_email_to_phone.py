"""Jamoa yozuvlaridan emailni olib tashlash, talabaga telefon qo'shish.

`TeamMember.phone` — FR-TEAM-005 ("bir talaba bir mavsumda faqat bitta
jamoada") qoidasining yangi kaliti, `apps/teams/services.py` shu maydon
bo'yicha tekshiradi.

Mavjud qatorlarga qiymat ko'chirilmaydi: loyiha ishga tushirilmagan, demo
baza tozalanib qaytadan seed qilinadi.
"""

from django.db import migrations, models

import apps.common.phone


class Migration(migrations.Migration):
    dependencies = [
        ("teams", "0002_alter_teamchangerequest_document_and_more"),
    ]

    operations = [
        migrations.RemoveField(model_name="team", name="contact_email"),
        migrations.RemoveField(model_name="coach", name="email"),
        migrations.RemoveField(model_name="teammember", name="email"),
        migrations.AddField(
            model_name="teammember",
            name="phone",
            field=models.CharField(
                default="",
                max_length=32,
                validators=[apps.common.phone.UzPhoneValidator()],
                verbose_name="phone number",
            ),
            preserve_default=False,
        ),
    ]

"""Jamoa yozuvlarida telefonni email bilan almashtirish — TZ §12.4 ga qaytish.

`0003_email_to_phone` ning teskarisi (o'sha migratsiya emailni o'chirib
telefon qo'shgan edi). Maydonlar TZ dagi nomlari bilan qaytadi:
`Team.contact_email`, `TeamMember.email`, `Coach.email`.

`TeamMember.email` — FR-TEAM-005 ("bir talaba bir mavsumda faqat bitta
jamoada") qoidasining kaliti, `apps/teams/services.py` shu maydon bo'yicha
`Lower()` bilan tekshiradi.

Mavjud qatorlarga qiymat KO'CHIRILMAYDI: telefondan email yasab bo'lmaydi va
baza baribir tozalanib qaytadan seed qilinadi. Shuning uchun majburiy maydon
`default=""` + `preserve_default=False` bilan qo'shiladi — bu `0003` dagi
aynan o'sha uslub.
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("teams", "0004_alter_coach_first_name_alter_coach_institution_and_more"),
    ]

    operations = [
        migrations.RemoveField(model_name="team", name="phone"),
        migrations.RemoveField(model_name="coach", name="phone"),
        migrations.RemoveField(model_name="teammember", name="phone"),
        migrations.AddField(
            model_name="team",
            name="contact_email",
            field=models.EmailField(blank=True, max_length=254, verbose_name="contact email"),
        ),
        migrations.AddField(
            model_name="coach",
            name="email",
            field=models.EmailField(blank=True, max_length=254, verbose_name="email"),
        ),
        migrations.AddField(
            model_name="teammember",
            name="email",
            field=models.EmailField(default="", max_length=254, verbose_name="email"),
            preserve_default=False,
        ),
    ]

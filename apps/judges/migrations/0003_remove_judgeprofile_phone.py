"""JudgeProfile.phone ni o'chirish (D4).

Endi `User.phone` majburiy va noyob — ikkinchi nusxa vaqt o'tib asosiy
raqamdan ajralib ketardi. Hakamning raqami hamma joyda `judge.user.phone`.
"""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("judges", "0002_alter_judgedocument_file"),
        ("accounts", "0002_user_phone"),
    ]

    operations = [
        migrations.RemoveField(model_name="judgeprofile", name="phone"),
    ]

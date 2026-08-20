"""User.phone qo'shish — email→telefon o'tishining 1-qadami.

Qo'lda yozilgan. Loyiha hali ishga tushirilmagan va haqiqiy foydalanuvchi yo'q,
shuning uchun qiymat KO'CHIRILMAYDI: mavjud qatorlarga o'rin egallovchi raqam
beriladi, baza baribir tozalanib qaytadan seed qilinadi. Uch bosqichli tartib
(nullable qo'shish → to'ldirish → unique qilish) ATAYLAB saqlangan — bo'sh
bo'lmagan bazada bitta `AddField(unique=True)` IntegrityError beradi.
"""

from django.db import migrations, models

import apps.common.phone


def fill_placeholder_phones(apps_registry, schema_editor):
    """Mavjud qatorlarga takrorlanmas O'RIN EGALLOVCHI raqam yozadi.

    Bu raqamlar haqiqiy emas va hech kimga tegishli emas — ular faqat
    `unique` + `NOT NULL` ni qo'yish uchun kerak. Demo baza qaytadan seed
    qilinganda ular yo'qoladi.
    """
    User = apps_registry.get_model("accounts", "User")
    for index, user in enumerate(User.objects.order_by("created_at", "id"), start=1):
        user.phone = f"+998{index:09d}"
        user.save(update_fields=["phone"])


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="phone",
            field=models.CharField(max_length=32, null=True),
        ),
        migrations.RunPython(fill_placeholder_phones, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="user",
            name="phone",
            field=models.CharField(
                max_length=32,
                unique=True,
                validators=[apps.common.phone.UzPhoneValidator()],
                verbose_name="phone number",
            ),
        ),
        migrations.AlterModelOptions(name="user", options={"ordering": ["phone"]}),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.CheckConstraint(
                condition=models.Q(phone__regex="^\\+998\\d{9}$"),
                name="user_phone_is_normalized_uz",
            ),
        ),
    ]

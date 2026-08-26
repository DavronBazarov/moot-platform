"""User.phone → User.email — identifikatorni TZ ga qaytarish.

Qo'lda yozilgan. `makemigrations` bu o'zgarishni `RemoveField`+`AddField`
juftligi deb ko'radi va uni bo'sh bo'lmagan bazada bajarib bo'lmaydi:
`AddField(unique=True, null=False)` darhol IntegrityError beradi.

Uch bosqichli tartib `0002_user_phone` dan ko'chirilgan (nullable qo'shish →
to'ldirish → unique qilish). Qiymat KO'CHIRILMAYDI: telefondan email yasab
bo'lmaydi, baza esa baribir tozalanib qaytadan seed qilinadi.

Ikkita tartib qarori ATAYLAB:

1. `RemoveConstraint` ustunni o'chirishdan OLDIN — aks holda migratsiya
   holati (state) o'chirilgan maydonga havola qilib qolardi.
2. `RemoveField("phone")` ENG OXIRIDA — yuqoridagi qadamlardan biri yiqilsa
   telefon hali joyida turadi va PostgreSQL butun migratsiyani bitta
   tranzaksiyada toza qaytaradi.

Teskari yurish ISHLAMAYDI: `RemoveField("phone")` ning teskarisi ustunni
darhol `unique=True` bilan qaytaradi, ya'ni bo'sh bo'lmagan bazada
IntegrityError beradi. Bu bilib turib qabul qilingan — orqaga qaytish
stsenariysi bazani tozalashdan iborat (`0003_remove_user_email` dagi kabi).
"""

from django.conf import settings
from django.db import migrations, models


def fill_placeholder_emails(apps_registry, schema_editor):
    """Mavjud qatorlarga takrorlanmas O'RIN EGALLOVCHI manzil yozadi.

    `.invalid` — RFC 2606 bilan band qilingan TLD: u hech qachon hal
    bo'lmaydi, ya'ni bu manzillarga xat ketmaydi va ular hech kimga tegishli
    emas. Hammasi kichik harfda — keyingi qadamdagi CheckConstraint ularni
    rad etmasligi kerak.
    """
    User = apps_registry.get_model("accounts", "User")
    for index, user in enumerate(User.objects.order_by("created_at", "id"), start=1):
        user.email = f"user-{index:06d}@placeholder.invalid"
        user.save(update_fields=["email"])


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0004_alter_user_first_name_alter_user_last_name"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="user",
            name="user_phone_is_normalized_uz",
        ),
        migrations.AddField(
            model_name="user",
            name="email",
            field=models.EmailField(max_length=254, null=True),
        ),
        migrations.AddField(
            model_name="user",
            name="email_verified_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="email verified at"),
        ),
        migrations.AddField(
            model_name="user",
            name="language",
            field=models.CharField(
                choices=settings.LANGUAGES,
                default=settings.LANGUAGE_CODE,
                max_length=5,
                verbose_name="interface language",
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="google_sub",
            field=models.CharField(blank=True, db_index=True, default="", max_length=64),
            preserve_default=False,
        ),
        migrations.RunPython(fill_placeholder_emails, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="user",
            name="email",
            field=models.EmailField(max_length=254, unique=True, verbose_name="email address"),
        ),
        migrations.AlterModelOptions(name="user", options={"ordering": ["email"]}),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.CheckConstraint(
                condition=models.Q(email__regex="^[^A-Z]*$"),
                name="user_email_is_lowercase",
            ),
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.UniqueConstraint(
                condition=models.Q(("google_sub", ""), _negated=True),
                fields=("google_sub",),
                name="user_google_sub_is_unique_when_set",
            ),
        ),
        migrations.RemoveField(model_name="user", name="phone"),
    ]

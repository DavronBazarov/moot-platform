"""Split `SeasonDeadline.description` into per-language columns.

Hand-written on purpose — see the note in
`apps/results/migrations/0002_award_translated_title_description.py`:
`makemigrations` would drop the existing text instead of copying it.
"""

from django.db import migrations, models
from django.db.models import F


def copy_forward(apps, schema_editor):
    SeasonDeadline = apps.get_model("competitions", "SeasonDeadline")
    SeasonDeadline.objects.update(description_uz=F("description"))


def copy_backward(apps, schema_editor):
    SeasonDeadline = apps.get_model("competitions", "SeasonDeadline")
    SeasonDeadline.objects.update(description=F("description_uz"))


class Migration(migrations.Migration):

    dependencies = [
        ('competitions', '0002_season_settings'),
    ]

    operations = [
        migrations.AddField(
            model_name='seasondeadline',
            name='description_uz',
            field=models.TextField(blank=True, verbose_name='Description (Uzbek)'),
        ),
        migrations.AddField(
            model_name='seasondeadline',
            name='description_ru',
            field=models.TextField(blank=True, verbose_name='Description (Russian)'),
        ),
        migrations.AddField(
            model_name='seasondeadline',
            name='description_en',
            field=models.TextField(blank=True, verbose_name='Description (English)'),
        ),
        migrations.RunPython(copy_forward, copy_backward),
        migrations.RemoveField(
            model_name='seasondeadline',
            name='description',
        ),
    ]

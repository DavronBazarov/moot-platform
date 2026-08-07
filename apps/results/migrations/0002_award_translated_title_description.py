"""Split `Award.title` / `Award.description` into per-language columns.

Hand-written on purpose. `makemigrations` sees this as RemoveField + AddField
and would DROP the existing text; the `RunPython` step below copies every row
into the `_uz` column (a single `UPDATE ... SET x = y` via `F()`) *before* the
old columns are removed, and copies back on reverse.
"""

from django.db import migrations, models
from django.db.models import F


def copy_forward(apps, schema_editor):
    Award = apps.get_model("results", "Award")
    Award.objects.update(title_uz=F("title"), description_uz=F("description"))


def copy_backward(apps, schema_editor):
    Award = apps.get_model("results", "Award")
    Award.objects.update(title=F("title_uz"), description=F("description_uz"))


class Migration(migrations.Migration):

    dependencies = [
        ('results', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='award',
            name='title_uz',
            field=models.CharField(default='', max_length=255, verbose_name='Title (Uzbek)'),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='award',
            name='title_ru',
            field=models.CharField(blank=True, max_length=255, verbose_name='Title (Russian)'),
        ),
        migrations.AddField(
            model_name='award',
            name='title_en',
            field=models.CharField(blank=True, max_length=255, verbose_name='Title (English)'),
        ),
        migrations.AddField(
            model_name='award',
            name='description_uz',
            field=models.TextField(blank=True, verbose_name='Description (Uzbek)'),
        ),
        migrations.AddField(
            model_name='award',
            name='description_ru',
            field=models.TextField(blank=True, verbose_name='Description (Russian)'),
        ),
        migrations.AddField(
            model_name='award',
            name='description_en',
            field=models.TextField(blank=True, verbose_name='Description (English)'),
        ),
        migrations.RunPython(copy_forward, copy_backward),
        migrations.AlterModelOptions(
            name='award',
            options={'ordering': ['type', 'title_uz']},
        ),
        # Reversibility only: `RemoveField.database_backwards` re-adds the
        # column exactly as the preceding state describes it. The original
        # `title` is NOT NULL with neither a default nor `blank=True`, so
        # Django computes an effective default of NULL and rolling back on a
        # non-empty table dies with "column title contains null values".
        # Giving it `default=''` first makes the rollback add the column with
        # an empty-string default, which `copy_backward` then overwrites.
        migrations.AlterField(
            model_name='award',
            name='title',
            field=models.CharField(default='', max_length=255),
        ),
        migrations.RemoveField(
            model_name='award',
            name='title',
        ),
        migrations.RemoveField(
            model_name='award',
            name='description',
        ),
    ]

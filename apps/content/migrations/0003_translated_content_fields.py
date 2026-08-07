"""Split every content text field into `_uz` / `_ru` / `_en` columns.

Hand-written on purpose: `makemigrations` sees the split as RemoveField +
AddField and would drop all existing text. Here the new columns are added
first, the data is copied with a single `UPDATE ... SET title_uz = title`
per model, and only then are the old columns dropped. PostgreSQL DDL is
transactional, so the whole file is all-or-nothing.
"""

from django.db import migrations, models
from django.db.models import F

# (model, base field names) — the source columns being fanned out into `_uz`.
COPIED_FIELDS = [
    ("NewsPost", ["title", "excerpt", "body"]),
    ("OfficialDocument", ["title", "description"]),
    ("MediaItem", ["title"]),
    ("Sponsor", ["description"]),
    ("Opportunity", ["title", "provider", "description", "eligibility", "related_award"]),
]


def copy_forward(apps, schema_editor):
    """Old single-language column -> `_uz` column (one UPDATE per model)."""
    for model_name, base_names in COPIED_FIELDS:
        model = apps.get_model("content", model_name)
        model.objects.update(**{f"{base}_uz": F(base) for base in base_names})


def copy_backward(apps, schema_editor):
    """`_uz` column -> restored single-language column."""
    for model_name, base_names in COPIED_FIELDS:
        model = apps.get_model("content", model_name)
        model.objects.update(**{base: F(f"{base}_uz") for base in base_names})


class Migration(migrations.Migration):
    dependencies = [
        ("content", "0002_alter_mediaitem_file_alter_officialdocument_file_and_more"),
    ]

    operations = [
        # -- 1. new columns ---------------------------------------------------
        migrations.AddField(
            model_name="newspost",
            name="title_uz",
            field=models.CharField(default="", max_length=255, verbose_name="Title (Uzbek)"),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="newspost",
            name="title_ru",
            field=models.CharField(blank=True, max_length=255, verbose_name="Title (Russian)"),
        ),
        migrations.AddField(
            model_name="newspost",
            name="title_en",
            field=models.CharField(blank=True, max_length=255, verbose_name="Title (English)"),
        ),
        migrations.AddField(
            model_name="newspost",
            name="excerpt_uz",
            field=models.TextField(blank=True, verbose_name="Excerpt (Uzbek)"),
        ),
        migrations.AddField(
            model_name="newspost",
            name="excerpt_ru",
            field=models.TextField(blank=True, verbose_name="Excerpt (Russian)"),
        ),
        migrations.AddField(
            model_name="newspost",
            name="excerpt_en",
            field=models.TextField(blank=True, verbose_name="Excerpt (English)"),
        ),
        migrations.AddField(
            model_name="newspost",
            name="body_uz",
            field=models.TextField(default="", verbose_name="Body (Uzbek)"),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="newspost",
            name="body_ru",
            field=models.TextField(blank=True, verbose_name="Body (Russian)"),
        ),
        migrations.AddField(
            model_name="newspost",
            name="body_en",
            field=models.TextField(blank=True, verbose_name="Body (English)"),
        ),
        migrations.AddField(
            model_name="officialdocument",
            name="title_uz",
            field=models.CharField(default="", max_length=255, verbose_name="Title (Uzbek)"),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="officialdocument",
            name="title_ru",
            field=models.CharField(blank=True, max_length=255, verbose_name="Title (Russian)"),
        ),
        migrations.AddField(
            model_name="officialdocument",
            name="title_en",
            field=models.CharField(blank=True, max_length=255, verbose_name="Title (English)"),
        ),
        migrations.AddField(
            model_name="officialdocument",
            name="description_uz",
            field=models.TextField(blank=True, verbose_name="Description (Uzbek)"),
        ),
        migrations.AddField(
            model_name="officialdocument",
            name="description_ru",
            field=models.TextField(blank=True, verbose_name="Description (Russian)"),
        ),
        migrations.AddField(
            model_name="officialdocument",
            name="description_en",
            field=models.TextField(blank=True, verbose_name="Description (English)"),
        ),
        migrations.AddField(
            model_name="mediaitem",
            name="title_uz",
            field=models.CharField(default="", max_length=255, verbose_name="Title (Uzbek)"),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="mediaitem",
            name="title_ru",
            field=models.CharField(blank=True, max_length=255, verbose_name="Title (Russian)"),
        ),
        migrations.AddField(
            model_name="mediaitem",
            name="title_en",
            field=models.CharField(blank=True, max_length=255, verbose_name="Title (English)"),
        ),
        migrations.AddField(
            model_name="sponsor",
            name="description_uz",
            field=models.TextField(blank=True, verbose_name="Description (Uzbek)"),
        ),
        migrations.AddField(
            model_name="sponsor",
            name="description_ru",
            field=models.TextField(blank=True, verbose_name="Description (Russian)"),
        ),
        migrations.AddField(
            model_name="sponsor",
            name="description_en",
            field=models.TextField(blank=True, verbose_name="Description (English)"),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="title_uz",
            field=models.CharField(default="", max_length=255, verbose_name="Title (Uzbek)"),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="opportunity",
            name="title_ru",
            field=models.CharField(blank=True, max_length=255, verbose_name="Title (Russian)"),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="title_en",
            field=models.CharField(blank=True, max_length=255, verbose_name="Title (English)"),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="provider_uz",
            field=models.CharField(blank=True, max_length=255, verbose_name="Provider (Uzbek)"),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="provider_ru",
            field=models.CharField(blank=True, max_length=255, verbose_name="Provider (Russian)"),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="provider_en",
            field=models.CharField(blank=True, max_length=255, verbose_name="Provider (English)"),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="description_uz",
            field=models.TextField(blank=True, verbose_name="Description (Uzbek)"),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="description_ru",
            field=models.TextField(blank=True, verbose_name="Description (Russian)"),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="description_en",
            field=models.TextField(blank=True, verbose_name="Description (English)"),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="eligibility_uz",
            field=models.TextField(blank=True, verbose_name="Eligibility (Uzbek)"),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="eligibility_ru",
            field=models.TextField(blank=True, verbose_name="Eligibility (Russian)"),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="eligibility_en",
            field=models.TextField(blank=True, verbose_name="Eligibility (English)"),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="related_award_uz",
            field=models.CharField(
                blank=True, max_length=255, verbose_name="Related award (Uzbek)"
            ),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="related_award_ru",
            field=models.CharField(
                blank=True, max_length=255, verbose_name="Related award (Russian)"
            ),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="related_award_en",
            field=models.CharField(
                blank=True, max_length=255, verbose_name="Related award (English)"
            ),
        ),
        # -- 2. copy the existing text into the `_uz` columns -----------------
        migrations.RunPython(copy_forward, copy_backward),
        # -- 3. make the NOT NULL columns re-creatable on rollback ------------
        # `RemoveField` does not record the field, so on reverse it rebuilds the
        # column from this state. Without a default, `ADD COLUMN ... NOT NULL`
        # fails on a non-empty table ("contains null values"). These AlterFields
        # emit no DDL going forward — they only give the rollback something to
        # backfill with before `copy_backward` runs.
        migrations.AlterField(
            model_name="newspost",
            name="title",
            field=models.CharField(default="", max_length=255),
        ),
        migrations.AlterField(
            model_name="newspost",
            name="body",
            field=models.TextField(default=""),
        ),
        migrations.AlterField(
            model_name="officialdocument",
            name="title",
            field=models.CharField(default="", max_length=255),
        ),
        migrations.AlterField(
            model_name="mediaitem",
            name="title",
            field=models.CharField(default="", max_length=255),
        ),
        migrations.AlterField(
            model_name="opportunity",
            name="title",
            field=models.CharField(default="", max_length=255),
        ),
        # -- 4. drop the old single-language columns --------------------------
        migrations.RemoveField(model_name="newspost", name="title"),
        migrations.RemoveField(model_name="newspost", name="excerpt"),
        migrations.RemoveField(model_name="newspost", name="body"),
        migrations.RemoveField(model_name="officialdocument", name="title"),
        migrations.RemoveField(model_name="officialdocument", name="description"),
        migrations.RemoveField(model_name="mediaitem", name="title"),
        migrations.RemoveField(model_name="sponsor", name="description"),
        migrations.RemoveField(model_name="opportunity", name="title"),
        migrations.RemoveField(model_name="opportunity", name="provider"),
        migrations.RemoveField(model_name="opportunity", name="description"),
        migrations.RemoveField(model_name="opportunity", name="eligibility"),
        migrations.RemoveField(model_name="opportunity", name="related_award"),
    ]

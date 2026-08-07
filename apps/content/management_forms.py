"""Admin-facing ModelForms for content CRUD (TZ §15.4, PLAN tasks 18-22).

Text fields are stored per language (`title_uz` / `title_ru` / `title_en`), so the
form field lists are expanded with `translated_field_names()` instead of naming
each column by hand — see `apps.common.i18n_fields`.
"""

from __future__ import annotations

from typing import Any

from django import forms
from django.forms.boundfield import BoundField
from django.utils.translation import gettext_lazy as _

from apps.common.i18n_fields import (
    CONTENT_FALLBACK_LANGUAGE,
    LANGUAGE_SUFFIXES,
    TranslatedText,
    translated_field_names,
)
from apps.competitions.forms import TailwindFormMixin
from apps.content.models import (
    FaqItem,
    MediaItem,
    NewsPost,
    OfficialDocument,
    Opportunity,
    SitePage,
    SiteSetting,
    Sponsor,
)

DATETIME_LOCAL_ATTRS = {"type": "datetime-local"}
DATE_ATTRS = {"type": "date"}

# Tab yorlig'idagi til nomlari. `settings.LANGUAGES` dagi yorliqlar ("O'zbekcha")
# saytning til almashtirgichi uchun; bu yerda maydon nomi sifatida o'qiladi.
LANGUAGE_LABELS = {
    "uz": _("Uzbek"),
    "ru": _("Russian"),
    "en": _("English"),
}


def _textareas(rows: int, *base_names: str) -> dict[str, forms.Textarea]:
    """A separate `Textarea` instance for every language column of `base_names`.

    Widgets are mutated in place by `TailwindFormMixin`, so each field needs its
    own instance rather than a shared one.
    """
    return {
        name: forms.Textarea(attrs={"rows": rows}) for name in translated_field_names(*base_names)
    }


class TranslatedModelFormMixin:
    """Splits the form's fields into a common group plus one group per language.

    A page form has twenty fields; in one column nobody can tell which language
    they are editing. The grouping is presentation only — validation, `Meta.fields`
    and saving are untouched — and is consumed by
    `templates/management/includes/lang_tabs.html`, which renders it as tabs.

    Which fields are translated is derived from the model itself: a field is
    `title_ru` only if the model declares `title = TranslatedText("title")`.
    Guessing from the `_ru` suffix alone would misfile any unrelated field that
    happens to end the same way.
    """

    @property
    def translated_bases(self) -> set[str]:
        model = self._meta.model  # type: ignore[attr-defined]
        bases: set[str] = set()
        for klass in model.__mro__:
            bases |= {
                name for name, value in vars(klass).items() if isinstance(value, TranslatedText)
            }
        return bases

    def _language_of(self, field_name: str) -> str | None:
        """`"title_ru"` → `"ru"`; a non-translated field → `None`."""
        base, _sep, suffix = field_name.rpartition("_")
        if suffix in LANGUAGE_SUFFIXES and base in self.translated_bases:
            return suffix
        return None

    @property
    def common_fields(self) -> list[BoundField]:
        """Fields that carry no language — slug, status, dates, flags."""
        return [self[name] for name in self.fields if self._language_of(name) is None]  # type: ignore[attr-defined]

    @property
    def language_tabs(self) -> list[dict[str, Any]]:
        """One entry per interface language, in `settings.LANGUAGES` order."""
        grouped: dict[str, list[BoundField]] = {code: [] for code in LANGUAGE_SUFFIXES}
        for name in self.fields:  # type: ignore[attr-defined]
            code = self._language_of(name)
            if code is not None:
                grouped[code].append(self[name])  # type: ignore[index]

        return [
            {
                "code": code,
                "label": LANGUAGE_LABELS.get(code, code),
                "fields": fields,
                "is_required": code == CONTENT_FALLBACK_LANGUAGE,
                "is_filled": any(field.value() for field in fields),
                "has_errors": any(field.errors for field in fields),
            }
            for code, fields in grouped.items()
            if fields
        ]

    def first_language_with_errors(self) -> str | None:
        """Language of the first tab holding an error, so the view can open it."""
        for tab in self.language_tabs:
            if tab["has_errors"]:
                return tab["code"]
        return None


class NewsPostForm(TranslatedModelFormMixin, TailwindFormMixin, forms.ModelForm):
    """`author` is not editable here — it is set to the acting admin in the view."""

    class Meta:
        model = NewsPost
        fields = [
            "season",
            *translated_field_names("title"),
            "slug",
            *translated_field_names("excerpt", "body"),
            "cover_image",
            "status",
            "published_at",
        ]
        widgets = {
            **_textareas(3, "excerpt"),
            **_textareas(10, "body"),
            "published_at": forms.DateTimeInput(attrs=DATETIME_LOCAL_ATTRS),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class OfficialDocumentForm(TranslatedModelFormMixin, TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = OfficialDocument
        fields = [
            "season",
            *translated_field_names("title"),
            "type",
            *translated_field_names("description"),
            "version",
            "file",
            "published_at",
            "is_public",
        ]
        widgets = {
            **_textareas(3, "description"),
            "published_at": forms.DateTimeInput(attrs=DATETIME_LOCAL_ATTRS),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class MediaItemForm(TranslatedModelFormMixin, TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = MediaItem
        fields = [
            "season",
            "type",
            *translated_field_names("title"),
            "file",
            "external_url",
            "thumbnail",
            "published_at",
        ]
        widgets = {
            "published_at": forms.DateTimeInput(attrs=DATETIME_LOCAL_ATTRS),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class SponsorForm(TranslatedModelFormMixin, TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = Sponsor
        fields = [
            "season",
            "name",
            "logo",
            "website",
            *translated_field_names("description"),
            "level",
            "display_order",
            "is_active",
        ]
        widgets = _textareas(3, "description")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class OpportunityForm(TranslatedModelFormMixin, TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = Opportunity
        fields = [
            "season",
            *translated_field_names("title"),
            "category",
            *translated_field_names("provider", "description", "eligibility", "related_award"),
            "deadline",
            "external_url",
            "file",
            "is_active",
            "published_at",
        ]
        widgets = {
            **_textareas(3, "description", "eligibility"),
            "deadline": forms.DateInput(attrs=DATE_ATTRS),
            "published_at": forms.DateTimeInput(attrs=DATETIME_LOCAL_ATTRS),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


# -- Editable site copy -------------------------------------------------------

MARKDOWN_HELP = _("Markdown is supported: **bold**, [link](/rules/), lists.")


def _mark_markdown(form: forms.ModelForm, *base_names: str) -> None:
    """Tell the admin that the field is markdown, in every language column."""
    for name in translated_field_names(*base_names):
        if name in form.fields:
            form.fields[name].help_text = MARKDOWN_HELP


class SitePageForm(TranslatedModelFormMixin, TailwindFormMixin, forms.ModelForm):
    """`slug` is deliberately absent: the four pages are fixed by
    `SitePageSlug`, so a template's `{% url %}` can never point at a page an
    admin renamed or removed."""

    class Meta:
        model = SitePage
        fields = [
            "is_published",
            *translated_field_names("title", "body"),
        ]
        widgets = _textareas(14, "body")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()
        _mark_markdown(self, "body")


class FaqItemForm(TranslatedModelFormMixin, TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = FaqItem
        fields = [
            "display_order",
            "is_active",
            *translated_field_names("question", "answer"),
        ]
        widgets = _textareas(8, "answer")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()
        _mark_markdown(self, "answer")


class SiteSettingForm(TranslatedModelFormMixin, TailwindFormMixin, forms.ModelForm):
    """The single site-wide record — organizer identity, contacts, social links."""

    class Meta:
        model = SiteSetting
        fields = [
            "contact_email",
            "contact_phone",
            "telegram_url",
            "facebook_url",
            "instagram_url",
            "youtube_url",
            *translated_field_names("organizer_name", "address"),
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()

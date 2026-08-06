"""Admin-facing ModelForms for content CRUD (TZ §15.4, PLAN tasks 18-22).

New file — does not touch apps/content/views.py, urls.py, models.py or admin.py,
which are owned by another agent.
"""

from __future__ import annotations

from django import forms

from apps.competitions.forms import TailwindFormMixin
from apps.content.models import MediaItem, NewsPost, OfficialDocument, Opportunity, Sponsor

DATETIME_LOCAL_ATTRS = {"type": "datetime-local"}
DATE_ATTRS = {"type": "date"}


class NewsPostForm(TailwindFormMixin, forms.ModelForm):
    """`author` is not editable here — it is set to the acting admin in the view."""

    class Meta:
        model = NewsPost
        fields = [
            "season",
            "title",
            "slug",
            "excerpt",
            "body",
            "cover_image",
            "status",
            "published_at",
        ]
        widgets = {
            "excerpt": forms.Textarea(attrs={"rows": 3}),
            "body": forms.Textarea(attrs={"rows": 10}),
            "published_at": forms.DateTimeInput(attrs=DATETIME_LOCAL_ATTRS),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class OfficialDocumentForm(TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = OfficialDocument
        fields = [
            "season",
            "title",
            "type",
            "description",
            "version",
            "file",
            "published_at",
            "is_public",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "published_at": forms.DateTimeInput(attrs=DATETIME_LOCAL_ATTRS),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class MediaItemForm(TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = MediaItem
        fields = ["season", "type", "title", "file", "external_url", "thumbnail", "published_at"]
        widgets = {
            "published_at": forms.DateTimeInput(attrs=DATETIME_LOCAL_ATTRS),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class SponsorForm(TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = Sponsor
        fields = [
            "season",
            "name",
            "logo",
            "website",
            "description",
            "level",
            "display_order",
            "is_active",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class OpportunityForm(TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = Opportunity
        fields = [
            "season",
            "title",
            "category",
            "provider",
            "description",
            "eligibility",
            "related_award",
            "deadline",
            "external_url",
            "file",
            "is_active",
            "published_at",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "eligibility": forms.Textarea(attrs={"rows": 3}),
            "deadline": forms.DateInput(attrs=DATE_ATTRS),
            "published_at": forms.DateTimeInput(attrs=DATETIME_LOCAL_ATTRS),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()

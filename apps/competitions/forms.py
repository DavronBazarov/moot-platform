from django import forms

from apps.common.form_styles import CHECKBOX_CLASSES, INPUT_CLASSES
from apps.common.i18n_fields import translated_field_names
from apps.competitions.models import Season, SeasonDeadline

DATETIME_LOCAL_ATTRS = {"type": "datetime-local"}


class TailwindFormMixin:
    """Barcha inputlarga umumiy forma uslubini qo'yadi (apps.common.form_styles)."""

    def _apply_tailwind_widgets(self) -> None:
        for field in self.fields.values():
            is_checkbox = isinstance(field.widget, forms.CheckboxInput)
            classes = CHECKBOX_CLASSES if is_checkbox else INPUT_CLASSES
            existing = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = f"{existing} {classes}".strip()


class SeasonForm(TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = Season
        fields = [
            "name",
            "year",
            "slug",
            "description",
            "timezone",
            "language",
            "status",
            "starts_at",
            "ends_at",
            "is_current",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "starts_at": forms.DateTimeInput(attrs=DATETIME_LOCAL_ATTRS),
            "ends_at": forms.DateTimeInput(attrs=DATETIME_LOCAL_ATTRS),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class SeasonDeadlineForm(TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = SeasonDeadline
        fields = [
            "type",
            "starts_at",
            "ends_at",
            "is_hard_deadline",
            *translated_field_names("description"),
        ]
        widgets = {
            "starts_at": forms.DateTimeInput(attrs=DATETIME_LOCAL_ATTRS),
            "ends_at": forms.DateTimeInput(attrs=DATETIME_LOCAL_ATTRS),
            **{
                name: forms.Textarea(attrs={"rows": 3})
                for name in translated_field_names("description")
            },
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()

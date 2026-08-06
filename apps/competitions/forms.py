from django import forms

from apps.competitions.models import Season, SeasonDeadline

TAILWIND_INPUT_CLASSES = "w-full rounded-md border border-slate-300 px-3 py-2 text-sm"

DATETIME_LOCAL_ATTRS = {"type": "datetime-local"}


class TailwindFormMixin:
    """Barcha (checkbox bo'lmagan) inputlarga Tailwind klasslarini qo'shadi."""

    def _apply_tailwind_widgets(self) -> None:
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                continue
            existing = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = f"{existing} {TAILWIND_INPUT_CLASSES}".strip()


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
        fields = ["type", "starts_at", "ends_at", "is_hard_deadline", "description"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "starts_at": forms.DateTimeInput(attrs=DATETIME_LOCAL_ATTRS),
            "ends_at": forms.DateTimeInput(attrs=DATETIME_LOCAL_ATTRS),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()

"""Forms for the team-facing memorandum UI (TZ FR-MEM-001..008, FR-MEM-006, §15.2).

Field-level validation here stays minimal (required-ness, widget `accept`
attributes). All real validation — file type/size, filename anonymity, deadline
and disqualification rules — lives in `apps.memorandums.services.upload_version`
and is surfaced to the user by the view, per the layering rule in CLAUDE.md.
"""

from django.forms import (
    CheckboxInput,
    ClearableFileInput,
    FileField,
    FileInput,
    Form,
    ModelForm,
    Textarea,
)
from django.utils.translation import gettext_lazy as _

from apps.memorandums.models import AIDeclaration

INPUT_CLASSES = (
    "w-full rounded-md border border-slate-300 px-3 py-2 text-sm "
    "focus:border-slate-500 focus:outline-none"
)
CHECKBOX_CLASSES = "mt-0.5 h-4 w-4 rounded border-slate-300 text-slate-900 focus:ring-slate-500"
FILE_INPUT_CLASSES = (
    "block w-full text-sm text-slate-600 "
    "file:mr-3 file:rounded-md file:border-0 file:bg-slate-100 file:px-3 file:py-1.5 "
    "file:text-sm file:font-medium hover:file:bg-slate-200"
)


def _style(fields) -> None:
    """Apply the project's Tailwind input styling to every widget in `fields`."""
    for field in fields.values():
        widget = field.widget
        if isinstance(widget, CheckboxInput):
            widget.attrs.setdefault("class", CHECKBOX_CLASSES)
        elif isinstance(widget, FileInput):
            widget.attrs.setdefault("class", FILE_INPUT_CLASSES)
        else:
            widget.attrs.setdefault("class", INPUT_CLASSES)


class MemorandumUploadForm(Form):
    """Two required files; `services.upload_version` does the real validation."""

    pdf_file = FileField(
        label=_("Memorandum (PDF)"),
        widget=ClearableFileInput(attrs={"accept": ".pdf"}),
    )
    editable_file = FileField(
        label=_("Editable file (DOC/DOCX)"),
        widget=ClearableFileInput(attrs={"accept": ".doc,.docx"}),
    )

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        _style(self.fields)


class AIDeclarationForm(ModelForm):
    """Create-or-update AI-use declaration (FR-MEM-006).

    `confirmed_by`/`confirmed_at` are set by the view on save, not exposed here.
    """

    class Meta:
        model = AIDeclaration
        fields = ("used_ai", "tools", "purpose", "usage_description", "declaration_file")
        widgets = {
            "usage_description": Textarea(attrs={"rows": 4}),
            "declaration_file": ClearableFileInput(attrs={"accept": ".pdf,.doc,.docx"}),
        }

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["tools"].label = _("AI tools used")
        self.fields["purpose"].label = _("Purpose of use")
        self.fields["usage_description"].label = _("How was AI used?")
        self.fields["declaration_file"].required = False
        self.fields["declaration_file"].help_text = _("Optional supporting document.")
        _style(self.fields)

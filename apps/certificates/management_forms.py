"""Admin-facing forms for certificate management (TZ FR-CER-001..005, §22).

New file — apps/certificates/{models,services,views,urls}.py (public verify/
download) are owned by another agent and are left untouched. Domain rules
("recipient name is required", "a revoke needs a reason") stay in
`apps.certificates.services`, the single source of truth — these forms only
shape the raw admin input. `CertificateTemplate` has no service (plain CRUD,
mirroring `apps.oral_rounds.management_forms.StageForm`/`VenueForm`).
"""

from __future__ import annotations

from django import forms
from django.utils.translation import gettext_lazy as _

from apps.certificates.models import CertificateTemplate, CertificateType
from apps.common.form_styles import TEXTAREA_CLASSES
from apps.competitions.forms import TailwindFormMixin
from apps.competitions.models import Season

TEXTAREA_ROWS_3 = {"rows": 3}
# The class is spelled out because `style_fields` uses `setdefault`: a widget
# that declares one keeps it, and this one needs both.
HTML_TEXTAREA_ATTRS = {"rows": 18, "class": f"{TEXTAREA_CLASSES} font-mono"}


class CertificateGenerateForm(TailwindFormMixin, forms.Form):
    """FR-CER-002,003: a single certificate. Recipient-name emptiness is
    re-validated by `apps.certificates.services.generate_certificate`."""

    season = forms.ModelChoiceField(label=_("Season"), queryset=Season.objects.order_by("-year"))
    recipient_type = forms.ChoiceField(label=_("Recipient type"), choices=CertificateType.choices)
    recipient_name = forms.CharField(label=_("Recipient name"))
    recipient_reference = forms.CharField(
        label=_("Reference (TeamMember / Judge / Coach ID)"), required=False
    )
    team_or_institution = forms.CharField(label=_("Team / institution"), required=False)
    award_title = forms.CharField(label=_("Award title"), required=False)
    template = forms.ModelChoiceField(
        label=_("Template"),
        queryset=CertificateTemplate.objects.filter(is_active=True),
        required=False,
        empty_label=_("— default template —"),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class CertificateRevokeForm(TailwindFormMixin, forms.Form):
    reason = forms.CharField(label=_("Revoke reason"), widget=forms.Textarea(attrs=TEXTAREA_ROWS_3))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()


class CertificateTemplateForm(TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = CertificateTemplate
        fields = ["season", "name", "type", "html_template", "background_file", "is_active"]
        widgets = {"html_template": forms.Textarea(attrs=HTML_TEXTAREA_ATTRS)}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["season"].queryset = Season.objects.order_by("-year")
        self._apply_tailwind_widgets()


class BulkGenerateForm(TailwindFormMixin, forms.Form):
    """FR-CER-002, §22: kicks off `apps.certificates.tasks.bulk_generate_certificates`."""

    season = forms.ModelChoiceField(label=_("Season"), queryset=Season.objects.order_by("-year"))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()

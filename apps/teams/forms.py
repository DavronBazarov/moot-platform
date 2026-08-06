"""Forms for the team-facing registration UI (TZ FR-TEAM-001..009, FR-AUTH-002)."""

from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.forms import (
    BooleanField,
    CharField,
    CheckboxInput,
    ClearableFileInput,
    DateInput,
    EmailInput,
    FileInput,
    ModelForm,
    PasswordInput,
    Textarea,
)
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import Roles, User
from apps.institutions.models import Institution
from apps.teams.models import Coach, Team, TeamChangeRequest, TeamMember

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
DOCUMENT_ACCEPT = ".pdf,.doc,.docx"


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


class RepresentativeSignupForm(ModelForm):
    """Public sign-up for a team representative (FR-TEAM-001, FR-AUTH-002).

    Creates a `User` with `role=Roles.TEAM`; the caller is responsible for sending
    the verification email (`apps.accounts.services.send_verification_email`).
    """

    password1 = CharField(
        label=_("Password"),
        strip=False,
        widget=PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    password2 = CharField(
        label=_("Confirm password"),
        strip=False,
        widget=PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text=_("Enter the same password again for confirmation."),
    )

    class Meta:
        model = User
        fields = ("email", "first_name", "last_name")
        widgets = {"email": EmailInput(attrs={"autocomplete": "email"})}

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        _style(self.fields)

    def clean_email(self) -> str:
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email=email).exists():
            raise ValidationError(_("An account with this email already exists."))
        return email

    def clean_password2(self) -> str:
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            raise ValidationError(_("Passwords do not match."))
        return password2

    def _post_clean(self) -> None:
        # `construct_instance` (called by `super()._post_clean()`) has already
        # populated `self.instance` with email/first_name/last_name, so password
        # similarity validation can compare against real user attributes.
        super()._post_clean()
        password = self.cleaned_data.get("password2")
        if password:
            try:
                password_validation.validate_password(password, self.instance)
            except ValidationError as error:
                self.add_error("password2", error)

    def save(self, commit: bool = True) -> User:
        user = super().save(commit=False)
        user.role = Roles.TEAM
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class TeamForm(ModelForm):
    """Team profile form (FR-TEAM-001). `institution`/`country`/`city` are plain
    text passthrough fields resolved onto `Team.institution` via
    `Institution.get_or_create_by_name` in `save()`.
    """

    institution = CharField(label=_("Institution name"), max_length=255)
    country = CharField(label=_("Country"), max_length=100, required=False)
    city = CharField(label=_("City"), max_length=100, required=False)
    consent_confirmed = BooleanField(
        label=_(
            "I confirm that the team and its members consent to the processing of "
            "their personal data for the purposes of this competition."
        ),
        required=True,
    )

    class Meta:
        model = Team
        fields = ("name", "contact_email", "phone", "consent_confirmed")

    field_order = [
        "name",
        "institution",
        "country",
        "city",
        "contact_email",
        "phone",
        "consent_confirmed",
    ]

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.institution_id:
            self.fields["institution"].initial = self.instance.institution.name
            self.fields["country"].initial = self.instance.institution.country
            self.fields["city"].initial = self.instance.institution.city
        self.order_fields(self.field_order)
        _style(self.fields)

    def save(self, commit: bool = True) -> Team:
        team = super().save(commit=False)
        team.institution = Institution.get_or_create_by_name(
            self.cleaned_data["institution"].strip(),
            country=self.cleaned_data.get("country", "").strip(),
            city=self.cleaned_data.get("city", "").strip(),
        )
        if commit:
            team.save()
        return team


class MemberForm(ModelForm):
    """Team member form (FR-TEAM-004)."""

    class Meta:
        model = TeamMember
        fields = (
            "first_name",
            "last_name",
            "middle_name",
            "birth_date",
            "email",
            "study_level",
            "course",
            "student_document",
            "translated_document",
        )
        widgets = {
            "birth_date": DateInput(attrs={"type": "date"}),
            "student_document": ClearableFileInput(attrs={"accept": DOCUMENT_ACCEPT}),
            "translated_document": ClearableFileInput(attrs={"accept": DOCUMENT_ACCEPT}),
        }

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        student_field = self.fields["student_document"]
        student_field.help_text = _("Proof of student status. PDF/DOC/DOCX.")
        translated_field = self.fields["translated_document"]
        translated_field.help_text = _("Certified translation, for foreign-language documents.")
        _style(self.fields)


class CoachForm(ModelForm):
    """Coach form — at most one per team, OneToOne (FR-TEAM-003)."""

    class Meta:
        model = Coach
        fields = ("first_name", "last_name", "position", "institution", "email", "phone")

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        _style(self.fields)


class ChangeRequestForm(ModelForm):
    """Post-approval composition-change request (FR-TEAM-009)."""

    class Meta:
        model = TeamChangeRequest
        fields = ("description", "document")
        widgets = {
            "description": Textarea(attrs={"rows": 4}),
            "document": ClearableFileInput(attrs={"accept": DOCUMENT_ACCEPT}),
        }

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        _style(self.fields)

"""Forms for the judge-facing cabinet UI (TZ FR-JUD-001..004, §15.3)."""

from typing import Any

from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.forms import (
    CharField,
    CheckboxInput,
    ClearableFileInput,
    FileInput,
    ModelChoiceField,
    ModelForm,
    PasswordInput,
    Textarea,
)
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import Roles, User
from apps.common.form_fields import (
    DEFAULT_COUNTRY,
    DateTimeLocalField,
    NormalizedEmailField,
    UzPhoneField,
)
from apps.common.form_styles import CHECKBOX_CLASSES, FILE_INPUT_CLASSES, INPUT_CLASSES
from apps.institutions.models import Institution
from apps.judges.models import (
    ConflictDeclaration,
    JudgeAvailability,
    JudgeDocument,
    JudgeExpertise,
    JudgeProfile,
)
from apps.teams.models import Team, TeamStatus

DOCUMENT_ACCEPT = ".pdf,.doc,.docx"


def _style(fields: dict[str, Any]) -> None:
    """Apply the project's Tailwind input styling to every widget in `fields`."""
    for field in fields.values():
        widget = field.widget
        if isinstance(widget, CheckboxInput):
            widget.attrs.setdefault("class", CHECKBOX_CLASSES)
        elif isinstance(widget, FileInput):
            widget.attrs.setdefault("class", FILE_INPUT_CLASSES)
        else:
            widget.attrs.setdefault("class", INPUT_CLASSES)


class JudgeSignupForm(ModelForm):
    """Public sign-up for a judge (FR-JUD-001).

    Creates a `User` with `role=Roles.JUDGE` identified by email address; the
    caller creates the linked `JudgeProfile`. The address is confirmed
    separately (FR-AUTH-002) and only the *submission* of the application is
    gated on that confirmation.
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
        field_classes = {"email": NormalizedEmailField}

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        _style(self.fields)

    def clean_email(self) -> str:
        # `NormalizedEmailField` has already lower-cased it, so a plain `=` IS
        # the case-insensitive comparison. Writing `__iexact` here would
        # quietly cover for a value that skipped the field.
        email = self.cleaned_data["email"]
        if User.objects.filter(email=email).exists():
            raise ValidationError(_("An account with this email address already exists."))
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
        user.role = Roles.JUDGE
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class JudgeProfileForm(ModelForm):
    """Judge profile form (FR-JUD-001) — editable only while status is draft.

    There is no `phone` field here: the judge's phone number now lives on
    `User` as the login identifier (D4), and a second copy on the profile would
    drift apart from it.
    """

    class Meta:
        model = JudgeProfile
        fields = (
            "organization",
            "position",
            "country",
            "years_of_experience",
            "biography",
            "languages",
        )
        widgets = {"biography": Textarea(attrs={"rows": 5})}

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # Faqat bo'sh maydonga taklif — allaqachon yozilgan mamlakatni
        # bosib o'tmaydi (mavsumdagi `year` bilan bir xil qoida).
        #
        # Qiymat AYNAN `self.initial` ga yoziladi, `fields[...].initial` ga emas:
        # `ModelForm` instansiyadan `initial` lug'atini to'ldiradi va unda bo'sh
        # `country` allaqachon turadi, `BoundField.value()` esa avval o'sha
        # lug'atga qaraydi — maydondagi `initial` ko'rinmay qolardi.
        if not self.instance.country:
            self.initial["country"] = DEFAULT_COUNTRY
        _style(self.fields)


class JudgeExpertiseForm(ModelForm):
    """Add a single expertise area (FR-JUD-001). `judge` is set by the view."""

    class Meta:
        model = JudgeExpertise
        fields = ("area", "note")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        _style(self.fields)


class JudgeDocumentForm(ModelForm):
    """Upload a supporting document (FR-JUD-001). `judge` is set by the view."""

    class Meta:
        model = JudgeDocument
        fields = ("document_type", "file")
        widgets = {"file": ClearableFileInput(attrs={"accept": DOCUMENT_ACCEPT})}

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["file"].help_text = _("CV, diploma or certificate. PDF/DOC/DOCX.")
        _style(self.fields)


class JudgeAvailabilityForm(ModelForm):
    """Add an availability window (FR-JUD-003). `judge` is set by the view."""

    # Declaring the field here replaces the model's, so the label has to be
    # restated — otherwise Django falls back to the field name and the form
    # shows "Start at" in every language.
    start_at = DateTimeLocalField(label=_("starts at"))
    end_at = DateTimeLocalField(label=_("ends at"))

    class Meta:
        model = JudgeAvailability
        fields = ("start_at", "end_at", "available", "note")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        _style(self.fields)

    def clean(self) -> dict[str, Any]:
        cleaned_data = super().clean()
        start_at = cleaned_data.get("start_at")
        end_at = cleaned_data.get("end_at")
        if start_at and end_at and end_at <= start_at:
            raise ValidationError(_("End time must be after start time."))
        return cleaned_data


class TeamChoiceField(ModelChoiceField):
    """Renders a `Team` choice using only its anonymous code — TZ security
    invariant #1: a judge must never see a team's real name.
    """

    def label_from_instance(self, obj: Team) -> str:
        return obj.anonymous_code or _("(no code assigned)")


class ConflictDeclarationForm(ModelForm):
    """Create a conflict-of-interest declaration (FR-JUD-004).

    The `team` choices are restricted to *approved* teams of the given `season`
    and labeled with their anonymous code only — team/institution names are
    never exposed for teams, per the anonymity invariant. Institution choices
    show the full list, since institution names are not secret.
    """

    class Meta:
        model = ConflictDeclaration
        fields = ("declaration_type", "team", "institution", "has_conflict", "details")
        widgets = {"details": Textarea(attrs={"rows": 3})}

    def __init__(self, *args: Any, season: Any = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # Shifr bo'yicha saralanadi, `Team` ning odatdagi `-created_at` tartibi
        # bo'yicha emas: shifr ataylab tasodifiy, chunki tartib ham ma'lumot —
        # ro'yxatdan o'tish ketma-ketligi bilan chiqarilsa, o'sha ma'lumot
        # qaytib kelardi.
        team_queryset = (
            Team.objects.filter(season=season, status=TeamStatus.APPROVED).order_by(
                "anonymous_code"
            )
            if season is not None
            else Team.objects.none()
        )
        self.fields["team"] = TeamChoiceField(
            queryset=team_queryset,
            required=False,
            label=_("Team"),
        )
        self.fields["institution"] = ModelChoiceField(
            queryset=Institution.objects.all(),
            required=False,
            label=_("Institution"),
        )
        self.order_fields(["declaration_type", "team", "institution", "has_conflict", "details"])
        _style(self.fields)

import zoneinfo

from django import forms
from django.conf import settings
from django.utils.text import slugify
from django.utils.timezone import localdate
from django.utils.translation import gettext_lazy as _

from apps.common.form_fields import DateTimeLocalInput
from apps.common.form_styles import style_fields
from apps.common.i18n_fields import translated_field_names
from apps.competitions.models import Season, SeasonDeadline

# A competition year outside this range is a typo, not a plan. The lower bound
# predates the first edition; the upper one is far enough away that nobody
# alive will hit it by accident.
MIN_SEASON_YEAR = 2020
MAX_SEASON_YEAR = 2100
# How far the calendar window may drift from the declared year. A season may
# legitimately open in December and close the next spring, so one year either
# way is allowed — more than that means the year and the dates disagree.
YEAR_DRIFT = 1


class TailwindFormMixin:
    """Apply the project's widget styling to every field on the form.

    This used to carry its own loop that told checkboxes from everything else
    and gave everything else `.input`. A file input styled as a text box puts
    the browser's own "Choose file" button inside a bordered field that is
    shaped for typing — nine of them across the management forms. Radios and
    multi-selects would have gone the same way.

    `style_fields` already knew all of that, and the docstring here already
    pointed at it. Now the code does too.
    """

    def _apply_tailwind_widgets(self) -> None:
        style_fields(self.fields)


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
            "starts_at": DateTimeLocalInput(),
            "ends_at": DateTimeLocalInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # `language` is the language the case and the season are run in, so the
        # choices are the ones the site itself speaks — free text here means a
        # typo silently becomes the season's language forever.
        self.fields["language"] = forms.ChoiceField(
            label=self.fields["language"].label,
            choices=settings.LANGUAGES,
            initial=self.instance.language or settings.LANGUAGE_CODE,
        )
        self.fields["year"].widget.attrs.update({"min": MIN_SEASON_YEAR, "max": MAX_SEASON_YEAR})
        # `_state.adding`, not `pk`: the primary key is a UUID with a default,
        # so an unsaved instance already carries one and `if not pk` would
        # never fire.
        if self.instance._state.adding:
            # A new season is nearly always this year's; read the year in the
            # competition's own zone rather than the server's, so a season
            # opened late on 31 December is not filed under the wrong one.
            self.fields["year"].initial = localdate().year
        self.fields["slug"].required = False
        self.fields["slug"].help_text = _("Leave empty to build it from the name and the year.")
        self.fields["timezone"].help_text = _("IANA name, for example Asia/Tashkent.")
        self._apply_tailwind_widgets()

    def clean_year(self) -> int:
        year = self.cleaned_data["year"]
        if not MIN_SEASON_YEAR <= year <= MAX_SEASON_YEAR:
            raise forms.ValidationError(
                _("Enter a year between %(min)s and %(max)s.")
                % {"min": MIN_SEASON_YEAR, "max": MAX_SEASON_YEAR}
            )
        return year

    def clean_timezone(self) -> str:
        name = (self.cleaned_data.get("timezone") or "").strip()
        if name not in zoneinfo.available_timezones():
            raise forms.ValidationError(
                _("Unknown time zone. Use an IANA name such as Asia/Tashkent.")
            )
        return name

    def clean(self) -> dict:
        """Cross-field rules: the window must run forwards and match the year.

        Each of these was reachable before: a season could end before it began,
        and its dates could sit in a different year than the one on the badge.
        Neither breaks anything loudly — they just make the calendar and the
        rankings quietly wrong.
        """
        cleaned = super().clean()
        starts_at, ends_at = cleaned.get("starts_at"), cleaned.get("ends_at")
        year = cleaned.get("year")

        if starts_at and ends_at and ends_at <= starts_at:
            self.add_error("ends_at", _("The season must end after it starts."))

        if year:
            for field in ("starts_at", "ends_at"):
                moment = cleaned.get(field)
                if moment and abs(moment.year - year) > YEAR_DRIFT:
                    self.add_error(
                        field,
                        _("This date is in %(actual)s but the season year is %(year)s.")
                        % {"actual": moment.year, "year": year},
                    )

        # A blank slug is filled in rather than rejected: it is derived data,
        # and asking a person to invent a unique identifier is asking for a
        # collision.
        if not cleaned.get("slug") and cleaned.get("name") and year:
            stem = slugify(cleaned["name"])
            # Season names usually carry the year already ("… Moot 2027"), and
            # appending it again gives `…-moot-2027-2027`.
            suffix = f"-{year}"
            candidate = (stem if stem.endswith(suffix) else stem + suffix)[:255]
            taken = Season.objects.filter(slug=candidate)
            if self.instance.pk:
                taken = taken.exclude(pk=self.instance.pk)
            if taken.exists():
                self.add_error(
                    "slug",
                    _("Enter an address for this season — %(slug)s is taken.")
                    % {"slug": candidate},
                )
            else:
                cleaned["slug"] = candidate
        return cleaned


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
            "starts_at": DateTimeLocalInput(),
            "ends_at": DateTimeLocalInput(),
            **{
                name: forms.Textarea(attrs={"rows": 3})
                for name in translated_field_names("description")
            },
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_tailwind_widgets()

    def clean(self) -> dict:
        """A deadline runs forwards and falls inside its own season.

        The season is set by the view, not by this form, so `self.instance`
        already carries it on both create and edit.
        """
        cleaned = super().clean()
        starts_at, ends_at = cleaned.get("starts_at"), cleaned.get("ends_at")

        if starts_at and ends_at and ends_at <= starts_at:
            self.add_error("ends_at", _("The deadline must end after it opens."))

        season = getattr(self.instance, "season", None)
        if season and ends_at:
            if season.starts_at and ends_at < season.starts_at:
                self.add_error("ends_at", _("This is before the season starts."))
            if season.ends_at and ends_at > season.ends_at:
                self.add_error("ends_at", _("This is after the season ends."))
        return cleaned

"""Every `datetime-local` input must be able to show its own value.

A browser's `datetime-local` field accepts exactly one syntax,
`YYYY-MM-DDTHH:MM`, and renders **empty** for anything else without
complaining. Django's default output is localised — under `uz` it produces
`15.01.2030 09:00:00` — so an edit form showed a blank box where a date
should be, and saving that blank wrote it back over the stored value.

Every form in the project had this, because getting it right means setting
`format` on the widget, which is easy to leave out and impossible to notice:
creating a record works, only editing one is broken.

The sweep test below is the one that matters. Fixing the eight forms was a
morning; the guard is what stops the ninth from arriving broken.
"""

from __future__ import annotations

import importlib
import inspect
import pkgutil

import pytest
from django import forms
from django.utils import timezone

import apps as apps_package
from apps.common.form_fields import DATETIME_LOCAL_FORMAT, DateTimeLocalInput

pytestmark = pytest.mark.django_db


def datetime_local_widgets() -> list[tuple[str, str, forms.Widget]]:
    """Every `datetime-local` widget on every form in the project."""
    found = []
    for module in pkgutil.walk_packages(apps_package.__path__, "apps."):
        if not module.name.endswith(("forms", "management_forms")):
            continue
        try:
            loaded = importlib.import_module(module.name)
        except Exception:  # noqa: S112 — a module that cannot import fails elsewhere
            continue
        for name, obj in vars(loaded).items():
            if not (
                inspect.isclass(obj)
                and issubclass(obj, forms.BaseForm)
                and obj not in (forms.Form, forms.ModelForm)
            ):
                continue
            try:
                form = obj()
            except Exception:  # noqa: S112 — forms needing constructor arguments
                continue
            for field_name, field in form.fields.items():
                if getattr(field.widget, "input_type", None) == "datetime-local":
                    found.append((f"{module.name}.{name}", field_name, field.widget))
    return found


def test_the_project_has_datetime_local_widgets():
    """Guard the guard: a rename must not turn the sweep into a no-op."""
    assert datetime_local_widgets()


def test_every_datetime_local_widget_can_render_its_value():
    wrong = [
        f"{form}.{field}"
        for form, field, widget in datetime_local_widgets()
        if widget.format != DATETIME_LOCAL_FORMAT
    ]

    assert not wrong, (
        "These widgets render a value the browser will silently discard, "
        f"leaving the field blank and erasing the stored date on save: {wrong}. "
        "Use `apps.common.form_fields.DateTimeLocalInput`."
    )


def test_widget_renders_the_syntax_the_browser_accepts():
    moment = timezone.make_aware(timezone.datetime(2030, 1, 15, 9, 0))

    rendered = DateTimeLocalInput().render("starts_at", moment)

    assert 'value="2030-01-15T09:00"' in rendered


def test_field_parses_what_the_browser_submits():
    from apps.common.form_fields import DateTimeLocalField

    parsed = DateTimeLocalField().clean("2030-01-15T09:00")

    assert (parsed.year, parsed.month, parsed.day) == (2030, 1, 15)
    assert (parsed.hour, parsed.minute) == (9, 0)


def test_editing_a_season_shows_the_dates_it_already_has():
    """The report that started this: the dates were there, the form was blank."""
    from apps.competitions.forms import SeasonForm
    from apps.competitions.models import Season

    season = Season.objects.create(
        name="Roundtrip",
        year=2030,
        slug="roundtrip-2030",
        starts_at=timezone.make_aware(timezone.datetime(2030, 1, 15, 9, 0)),
        ends_at=timezone.make_aware(timezone.datetime(2030, 12, 20, 18, 0)),
    )

    form = SeasonForm(instance=season)

    assert 'value="2030-01-15T09:00"' in str(form["starts_at"])
    assert 'value="2030-12-20T18:00"' in str(form["ends_at"])

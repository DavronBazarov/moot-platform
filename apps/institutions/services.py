"""Institution admin business actions (TZ §12.3: normalized-name dedup)."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext as _

from apps.audit.services import log_action
from apps.institutions.models import Institution


def merge_institutions(
    primary: Institution, duplicate: Institution, actor, request=None
) -> Institution:
    """Repoints `duplicate`'s teams to `primary`, then deletes `duplicate`.

    Used to clean up near-duplicate institution records created by free-text
    entry (TZ §12.3 normalization only catches whitespace/case variants, not
    genuine misspellings — this is the manual admin fallback).
    """
    if primary.pk == duplicate.pk:
        raise ValidationError(_("Cannot merge an institution into itself."))

    before = {"duplicate": str(duplicate.pk), "name": duplicate.name}
    with transaction.atomic():
        duplicate.teams.update(institution=primary)
        duplicate.delete()

    log_action(
        actor=actor,
        action="institution.merged",
        obj=primary,
        before=before,
        after={"primary": str(primary.pk), "name": primary.name},
        request=request,
    )
    return primary

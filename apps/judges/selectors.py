"""Read-side queries for the judge cabinet (TZ §15.3)."""

from apps.accounts.models import User
from apps.judges.models import JudgeProfile


def get_profile(user: User) -> JudgeProfile | None:
    """Return `user`'s judge profile with related objects prefetched, or `None`.

    A user has at most one judge profile (`OneToOneField`), so this is safe to
    resolve with `.first()`.
    """
    return (
        JudgeProfile.objects.filter(user=user)
        .prefetch_related("expertises", "documents", "availability", "conflicts")
        .first()
    )

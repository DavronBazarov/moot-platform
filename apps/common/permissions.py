from functools import wraps

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.utils.translation import gettext as _


def role_required(*roles):
    """View decorator: request.user roli berilgan rollardan biri bo'lishi shart.

    Superuser har doim o'tadi. Permission tekshiruvi HAR DOIM server tomonda —
    frontendda tugma yashirish himoya hisoblanmaydi (TZ §18.2).
    """

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = request.user
            if not user.is_authenticated:
                from django.contrib.auth.views import redirect_to_login

                return redirect_to_login(request.get_full_path())
            if user.is_superuser or user.role in roles:
                return view_func(request, *args, **kwargs)
            raise PermissionDenied

        return _wrapped

    return decorator


class RoleRequiredMixin(LoginRequiredMixin):
    """CBV mixin: `allowed_roles` dagi rollargagina ruxsat."""

    allowed_roles: tuple = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not (request.user.is_superuser or request.user.role in self.allowed_roles):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class EmailVerifiedRequiredMixin(LoginRequiredMixin):
    """CBV mixin: a friendly detour for an account whose address is unconfirmed.

    This is COURTESY, NOT the guard. The invariant itself lives in
    `apps.accounts.services.require_verified_email`, called from the
    `→ SUBMITTED` transitions in `apps.teams.services` and
    `apps.judges.services` — that is the only place every door passes through
    (both cabinets, the seed script, the management panel, the shell).

    What this adds is that a person clicking "Submit" lands on the page that
    can fix the problem, instead of on their dashboard with a red banner.
    Order it AFTER the role mixin (`class SubmitView(RepresentativeRequiredMixin,
    EmailVerifiedRequiredMixin, View)`), so a judge poking at `/team/submit/`
    still gets 403 rather than an invitation to confirm their address.
    """

    def dispatch(self, request, *args, **kwargs):
        user = request.user
        if user.is_authenticated and not user.is_email_verified:
            messages.error(
                request,
                _("Confirm your email address before submitting the application."),
            )
            return redirect("accounts:verify-email-status")
        return super().dispatch(request, *args, **kwargs)

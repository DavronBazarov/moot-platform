from functools import wraps

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied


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

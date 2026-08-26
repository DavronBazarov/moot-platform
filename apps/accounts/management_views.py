"""Admin-facing user directory + password reset (TZ FR-AUTH-003, FR-AUTH-005).

YANGI FAYL. Email loyihadan olib tashlangach "parolni unutdim" tokenli oqimi
yo'q: parolni faqat administrator tiklaydi va yangi parolni foydalanuvchiga
telefon orqali aytadi (SMS TZ §11 qamroviga kirmaydi).

`apps/accounts/{views,forms,urls}.py` (ochiq kirish oqimi) boshqa vazifaning
egaligida — bu modul faqat boshqaruv paneli uchun va o'z marshrut fayliga
(`management_urls.py`) ega, xuddi `apps.judges.management_views` kabi.
"""

from __future__ import annotations

import logging
from typing import Any

from axes.utils import reset as axes_reset
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import DetailView

from apps.accounts.management_forms import (
    AdminPasswordResetForm,
    UserActiveToggleForm,
    generate_temp_password,
)
from apps.accounts.models import Roles, User
from apps.audit.services import log_action
from apps.common.permissions import RoleRequiredMixin
from apps.content.management_views import SearchableListView
from apps.notifications.services import notify_user

logger = logging.getLogger(__name__)

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)

# Bu rollarga tegish uchun superadministrator bo'lish kerak: oddiy administrator
# boshqa administratorning parolini tiklay olsa — bu to'g'ridan-to'g'ri
# imtiyoz oshirish (privilege escalation) yo'li bo'lardi.
PRIVILEGED_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)


class ManagementRoleMixin(RoleRequiredMixin):
    allowed_roles = MANAGEMENT_ROLES


def can_manage_account(actor: User, target: User) -> bool:
    """Kim kimning hisobiga (parol, blok) ta'sir qila oladi.

    Qoidalar:
      * o'z hisobiga emas — parolni o'zi `/accounts/password/` orqali
        o'zgartiradi, o'zini bloklash esa panelni qulflab qo'yardi;
      * imtiyozli hisob (superuser / administrator / superadministrator) —
        faqat superadministrator yoki superuser uchun.
    """
    if actor.pk == target.pk:
        return False
    if target.is_superuser or target.role in PRIVILEGED_ROLES:
        return actor.is_superuser or actor.role == Roles.SUPERADMIN
    return actor.is_superuser or actor.role in MANAGEMENT_ROLES


def _clear_lockout(target: User) -> None:
    """django-axes blokini tozalaydi.

    Blokirovkada turgan foydalanuvchi yangi parol bilan ham kira olmasdi —
    administrator "parolni tikladim" deb aytadi, foydalanuvchi esa baribir
    kira olmaydi va sabab ko'rinmaydi.
    """
    try:
        axes_reset(username=target.phone)
    except Exception:  # noqa: BLE001 — axes yotsa ham parol tiklash oqimi to'xtamaydi
        logger.exception("Could not reset axes lockout for user %s", target.pk)


class UserListView(SearchableListView):
    """`management/users/` — telefon/F.I.Sh. bo'yicha qidiruv, rol/holat filtri."""

    model = User
    template_name = "management/accounts/list.html"
    context_object_name = "users"
    search_fields = ("phone", "first_name", "last_name")

    def get_queryset(self) -> QuerySet[User]:
        queryset = super().get_queryset()
        role = self.request.GET.get("role", "").strip()
        if role:
            queryset = queryset.filter(role=role)
        is_active = self.request.GET.get("is_active", "").strip()
        if is_active in {"1", "0"}:
            queryset = queryset.filter(is_active=is_active == "1")
        return queryset.order_by("phone")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["role_choices"] = Roles.choices
        context["selected_role"] = self.request.GET.get("role", "")
        context["selected_is_active"] = self.request.GET.get("is_active", "")
        return context


class UserDetailView(ManagementRoleMixin, DetailView):
    """Telefon, F.I.Sh., rol, holat, oxirgi kirish + parol tiklash formasi."""

    model = User
    template_name = "management/accounts/detail.html"
    context_object_name = "user_obj"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        target = self.object
        context.setdefault("form", AdminPasswordResetForm(target=target))
        context.setdefault("toggle_form", UserActiveToggleForm())
        # Tugmani yashirish HIMOYA EMAS — view ham baribir tekshiradi (TZ §18.2).
        context["can_manage"] = can_manage_account(self.request.user, target)
        return context


class UserPasswordResetView(ManagementRoleMixin, View):
    """`POST management/users/<uuid:pk>/reset-password/` (FR-AUTH-003 o'rniga).

    Javob ATAYLAB redirect EMAS: yangi parol `messages` orqali uzatilsa
    sessiya/cookie storage'iga tushardi. Parol faqat shu javobning tanasida,
    bir marta ko'rsatiladi.

    Yon ta'sirlar:
      1. `set_password` `get_session_auth_hash` ni o'zgartiradi — nishonning
         barcha jonli sessiyalari darhol bekor bo'ladi;
      2. parol qayta ko'rsatilmaydi (sahifa yangilansa yo'qoladi);
      3. yangi parolni administrator telefon orqali yetkazadi.
    """

    def post(self, request: HttpRequest, pk) -> HttpResponse:
        target = get_object_or_404(User, pk=pk)
        if not can_manage_account(request.user, target):
            raise PermissionDenied
        form = AdminPasswordResetForm(request.POST, target=target)
        if not form.is_valid():
            messages.error(
                request, _("Could not reset the password. Please correct the errors below.")
            )
            return render(
                request,
                "management/accounts/detail.html",
                {
                    "user_obj": target,
                    "form": form,
                    "toggle_form": UserActiveToggleForm(),
                    "can_manage": True,
                },
                status=400,
            )

        new_password = form.cleaned_data["new_password"] or generate_temp_password()
        target.set_password(new_password)
        target.save(update_fields=["password", "updated_at"])

        # Audit MAJBURIY (FR-AUD-002). Parolning O'ZI hech qachon yozilmaydi.
        log_action(
            actor=request.user,
            action="user.password_reset",
            obj=target,
            after={"phone": target.phone, "role": target.role},
            reason=form.cleaned_data["reason"],
            request=request,
        )
        # Email yo'q — kabinet bildirishnomasi YAGONA kanal (FR-NOT-002).
        notify_user(
            target,
            _("Your password was reset"),
            _(
                "An administrator reset your password. If this was not expected, "
                "contact the Organizing Committee immediately."
            ),
            notification_type="account",
        )
        _clear_lockout(target)

        # Faqat AMAL tasdiqlanadi. Parolning O'ZI hech qachon `messages` ga
        # qo'yilmaydi — u sessiya/cookie storage'ida qolib ketardi (yuqoridagi
        # izohga qarang); yangi parol faqat quyidagi javob tanasida ko'rinadi.
        messages.success(request, _("Password reset."))
        return render(
            request,
            "management/accounts/password_result.html",
            {"user_obj": target, "new_password": new_password},
        )


class UserActiveToggleView(ManagementRoleMixin, View):
    """`POST management/users/<uuid:pk>/toggle-active/` — FR-AUTH-005.

    Bloklangan hisob kira olmaydi (`is_active=False` ni Django'ning o'zi
    `ModelBackend` da rad etadi), lekin ma'lumotlari va tarixi saqlanadi —
    shuning uchun o'chirish emas, aynan bloklash.
    """

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        target = get_object_or_404(User, pk=pk)
        if not can_manage_account(request.user, target):
            raise PermissionDenied
        form = UserActiveToggleForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("A reason is required."))
            return redirect("accounts_mgmt:detail", pk=target.pk)

        was_active = target.is_active
        target.is_active = not was_active
        target.save(update_fields=["is_active", "updated_at"])

        log_action(
            actor=request.user,
            action="user.blocked" if was_active else "user.unblocked",
            obj=target,
            before={"is_active": was_active},
            after={"is_active": target.is_active},
            reason=form.cleaned_data["reason"],
            request=request,
        )
        if was_active:
            notify_user(
                target,
                _("Your account was blocked"),
                _(
                    "An administrator temporarily blocked your account. "
                    "Contact the Organizing Committee for details."
                ),
                notification_type="account",
            )
            messages.success(request, _("Account blocked."))
        else:
            notify_user(
                target,
                _("Your account was unblocked"),
                _("An administrator restored access to your account."),
                notification_type="account",
            )
            # Blok davomida to'plangan muvaffaqiyatsiz urinishlar qolib ketmasin.
            _clear_lockout(target)
            messages.success(request, _("Account unblocked."))
        return redirect("accounts_mgmt:detail", pk=target.pk)

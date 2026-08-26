"""Admin-facing user directory (TZ FR-AUTH-002, FR-AUTH-003, FR-AUTH-005).

Two of the three actions here exist BECAUSE the self-service flows can fail in
a way nothing else can recover from: a mailbox that is dead, full, or was
mistyped at sign-up swallows both the reset link and the confirmation link,
and no amount of retrying fixes it. So an administrator can hand out a
temporary password (shown once on screen, never mailed) and mark an address
confirmed, both with a mandatory reason and an audit row.

`apps/accounts/{views,forms,urls}.py` hold the public flow; this module is
only for the management panel and has its own route file
(`management_urls.py`), like `apps.judges.management_views`.
"""

from __future__ import annotations

import logging
from typing import Any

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
    UserVerifyEmailForm,
    generate_temp_password,
)
from apps.accounts.models import Roles, User
from apps.accounts.services import SOURCE_ADMIN, clear_lockout, mark_email_verified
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


class UserListView(SearchableListView):
    """`management/users/` — manzil/F.I.Sh. bo'yicha qidiruv, rol/holat filtri."""

    model = User
    template_name = "management/accounts/list.html"
    context_object_name = "users"
    search_fields = ("email", "first_name", "last_name")

    def get_queryset(self) -> QuerySet[User]:
        queryset = super().get_queryset()
        role = self.request.GET.get("role", "").strip()
        if role:
            queryset = queryset.filter(role=role)
        is_active = self.request.GET.get("is_active", "").strip()
        if is_active in {"1", "0"}:
            queryset = queryset.filter(is_active=is_active == "1")
        return queryset.order_by("email")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["role_choices"] = Roles.choices
        context["selected_role"] = self.request.GET.get("role", "")
        context["selected_is_active"] = self.request.GET.get("is_active", "")
        return context


class UserDetailView(ManagementRoleMixin, DetailView):
    """Manzil, F.I.Sh., rol, holat, oxirgi kirish + parol/tasdiqlash formalari."""

    model = User
    template_name = "management/accounts/detail.html"
    context_object_name = "user_obj"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        target = self.object
        context.setdefault("form", AdminPasswordResetForm(target=target))
        context.setdefault("toggle_form", UserActiveToggleForm())
        context.setdefault("verify_form", UserVerifyEmailForm())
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
      3. yangi parolni administrator ishonchli kanal orqali yetkazadi —
         XAT BILAN EMAS: parol tiklashning butun ma'nosi pochta qutisiga
         kira olmayotgan odamga yordam berish.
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
                    "verify_form": UserVerifyEmailForm(),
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
            after={"email": target.email, "role": target.role},
            reason=form.cleaned_data["reason"],
            request=request,
        )
        # Bildirishnoma + xat (FR-NOT-002). Xatda YANGI PAROL YO'Q — faqat
        # "parolingiz tiklandi" fakti, ya'ni jurnalga ham hech narsa tushmaydi.
        notify_user(
            target,
            _("Your password was reset"),
            _(
                "An administrator reset your password. If this was not expected, "
                "contact the Organizing Committee immediately."
            ),
            notification_type="account",
        )
        clear_lockout(target)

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
            clear_lockout(target)
            messages.success(request, _("Account unblocked."))
        return redirect("accounts_mgmt:detail", pk=target.pk)


class UserVerifyEmailView(ManagementRoleMixin, View):
    """`POST management/users/<uuid:pk>/verify-email/` — FR-AUTH-002.

    ONE-WAY ONLY. There is deliberately no "un-verify" button: it would let an
    administrator switch off somebody's ability to submit an application while
    leaving nothing on screen to explain it. Blocking an account at least says
    "blocked"; a silently withdrawn confirmation looks like a broken button.

    This exists for the failure mode email brought with it — a mailbox that is
    dead, full, or was mistyped at sign-up — where no number of resends will
    ever deliver the link and the administrator has confirmed the person's
    identity some other way. Hence the mandatory reason.
    """

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        target = get_object_or_404(User, pk=pk)
        if not can_manage_account(request.user, target):
            raise PermissionDenied
        form = UserVerifyEmailForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("A reason is required."))
            return redirect("accounts_mgmt:detail", pk=target.pk)

        changed = mark_email_verified(
            target,
            source=SOURCE_ADMIN,
            actor=request.user,
            reason=form.cleaned_data["reason"],
            request=request,
        )
        if not changed:
            messages.info(request, _("This email address is already confirmed."))
            return redirect("accounts_mgmt:detail", pk=target.pk)

        notify_user(
            target,
            _("Your email address was confirmed"),
            _(
                "An administrator confirmed your email address. You can now submit "
                "your application."
            ),
            notification_type="account",
        )
        messages.success(request, _("Email address marked as confirmed."))
        return redirect("accounts_mgmt:detail", pk=target.pk)

"""HTTP views for the judge-facing cabinet UI (TZ FR-JUD-001..004, §15.3).

Business logic (status transitions, conflict confirmation) lives in
`apps.judges.services` — views only orchestrate requests/responses and call
into it. Read-only aggregation lives in `apps.judges.selectors`.
"""

from typing import Any

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import FormView, TemplateView

from apps.accounts.models import Roles
from apps.accounts.services import send_verification_email
from apps.common.badges import badge
from apps.common.permissions import EmailVerifiedRequiredMixin
from apps.competitions.selectors import get_current_season
from apps.judges import services
from apps.judges.forms import (
    ConflictDeclarationForm,
    JudgeAvailabilityForm,
    JudgeDocumentForm,
    JudgeExpertiseForm,
    JudgeProfileForm,
    JudgeSignupForm,
)
from apps.judges.models import (
    ConflictDeclaration,
    JudgeAvailability,
    JudgeDocument,
    JudgeExpertise,
    JudgeProfile,
    JudgeStatus,
)
from apps.notifications.services import ACCOUNT, notify_user

EDITABLE_STATUSES = (JudgeStatus.DRAFT,)

STATUS_BADGE_CLASSES = {
    JudgeStatus.DRAFT: badge("gray"),
    JudgeStatus.SUBMITTED: badge("primary"),
    JudgeStatus.UNDER_REVIEW: badge("amber"),
    JudgeStatus.APPROVED: badge("green"),
    JudgeStatus.REJECTED: badge("red"),
    JudgeStatus.SUSPENDED: badge("amber"),
}
DEFAULT_BADGE_CLASS = badge("gray")


def _report_form_errors(request: HttpRequest, form: Any, fallback: str) -> None:
    """Surface a rejected form through `messages` (mirrors `apps.teams.views`).

    Non-field errors carry the precise reason (end time before start time,
    a declaration that names nobody, ...) so they are relayed verbatim; field
    errors are already rendered next to their inputs, so those fall back to
    `fallback`, which names what did not happen.
    """
    errors = form.non_field_errors()
    for error in errors:
        messages.error(request, error)
    if not errors:
        messages.error(request, fallback)


# -- Public sign-up -----------------------------------------------------------


class JudgeSignupView(FormView):
    """Public sign-up for a judge (FR-JUD-001)."""

    template_name = "judges/signup.html"
    form_class = JudgeSignupForm

    def form_valid(self, form: JudgeSignupForm) -> HttpResponse:
        user = form.save()
        JudgeProfile.objects.create(user=user)
        # The judge lands in the cabinet immediately; only SUBMITTING the
        # application waits for the address to be confirmed (FR-AUTH-002).
        # `backend=` is required: AUTHENTICATION_BACKENDS holds two backends
        # (axes + ModelBackend) and `login()` cannot pick one on its own.
        login(self.request, user, backend="django.contrib.auth.backends.ModelBackend")
        notify_user(
            user,
            _("Welcome to the International Digital Law Moot"),
            _("Your account has been created. Complete your judge profile here."),
            url=reverse("judges:dashboard"),
            notification_type=ACCOUNT,
        )
        # Never raises — a dead relay must not turn a successful sign-up into
        # a 500; the cabinet has a "send it again" button either way.
        send_verification_email(user, request=self.request)
        messages.success(
            self.request,
            _("Your account has been created. We sent a confirmation link to %(email)s.")
            % {"email": user.email},
        )
        return redirect("judges:dashboard")

    def form_invalid(self, form: JudgeSignupForm) -> HttpResponse:
        _report_form_errors(
            self.request,
            form,
            _("Your account was not created. Please correct the highlighted fields."),
        )
        return super().form_invalid(form)


# -- Cabinet access control -----------------------------------------------------


class JudgeRequiredMixin(LoginRequiredMixin):
    """CBV mixin: only judges may access `/judge/*` views.

    - Anonymous users are redirected to login (standard `LoginRequiredMixin`).
    - Authenticated users with a role other than `Roles.JUDGE` get a 403 (permission
      checks always happen server-side — TZ security invariant #3).
    - On success, `self.profile` is set to the caller's `JudgeProfile`, created on
      the fly if it is somehow missing (it is normally created at sign-up time).

    There is no verification gate: the identifier is an email address and no
    confirmation channel exists (`docs/tz-chetlashish.md`).
    """

    def _judge_guard(self, request: HttpRequest) -> HttpResponse | None:
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if request.user.role != Roles.JUDGE:
            raise PermissionDenied
        self.profile, __ = JudgeProfile.objects.get_or_create(user=request.user)
        return None

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._judge_guard(request)
        if guard is not None:
            return guard
        return super().dispatch(request, *args, **kwargs)


# -- Dashboard ------------------------------------------------------------------


def _build_checklist(profile: JudgeProfile) -> list[dict[str, Any]]:
    profile_filled = bool(
        profile.organization and profile.country and profile.years_of_experience is not None
    )
    # Bandlar VAZIFA sifatida yoziladi ("Profilni to'ldirish"), tugallangan ish
    # sifatida emas ("Profil to'ldirildi"): yonidagi nishon allaqachon
    # "Bajarildi" yoki "Kutilmoqda" deb turadi, sarlavha ham o'tgan zamonda
    # yozilsa bajarilmagan band bajarilgandek o'qiladi.
    return [
        {"label": _("Fill in the profile"), "done": profile_filled},
        {"label": _("Add at least one expertise area"), "done": profile.expertises.exists()},
        {"label": _("Upload at least one document"), "done": profile.documents.exists()},
        {"label": _("Submit application"), "done": profile.status != JudgeStatus.DRAFT},
    ]


class DashboardView(JudgeRequiredMixin, TemplateView):
    """The judge cabinet hub (TZ §15.3)."""

    template_name = "judges/dashboard.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        profile = self.profile
        season = get_current_season()
        context["profile"] = profile
        context["season"] = season
        context["status_badge_class"] = STATUS_BADGE_CLASSES.get(
            profile.status, DEFAULT_BADGE_CLASS
        )
        context["status_label"] = profile.get_status_display()
        context["can_edit"] = profile.status in EDITABLE_STATUSES
        context["checklist"] = _build_checklist(profile)
        context["pending_conflicts_count"] = (
            ConflictDeclaration.objects.filter(
                judge=profile, season=season, confirmed_at__isnull=True
            ).count()
            if season is not None
            else 0
        )
        return context


# -- Profile ----------------------------------------------------------------


class ProfileView(JudgeRequiredMixin, View):
    """`/judge/profile/` — editable only in draft status (FR-JUD-001)."""

    template_name = "judges/profile_form.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._judge_guard(request)
        if guard is not None:
            return guard
        self.can_edit = self.profile.status in EDITABLE_STATUSES
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = JudgeProfileForm(instance=self.profile)
        return self._render(form)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if not self.can_edit:
            messages.info(request, _("Your profile can no longer be edited."))
            return redirect("judges:profile")
        form = JudgeProfileForm(request.POST, instance=self.profile)
        if form.is_valid():
            form.save()
            messages.success(request, _("Profile saved."))
            return redirect("judges:dashboard")
        _report_form_errors(
            request,
            form,
            _("The profile was not saved. Please correct the highlighted fields."),
        )
        return self._render(form)

    def _render(self, form: JudgeProfileForm) -> HttpResponse:
        return render(
            self.request,
            self.template_name,
            {"profile": self.profile, "form": form, "can_edit": self.can_edit},
        )


# -- Expertise ----------------------------------------------------------------


class ExpertiseView(JudgeRequiredMixin, View):
    """`/judge/expertise/` — list + add; block when not draft (FR-JUD-001)."""

    template_name = "judges/expertise_list.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._judge_guard(request)
        if guard is not None:
            return guard
        self.can_edit = self.profile.status in EDITABLE_STATUSES
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = JudgeExpertiseForm()
        return self._render(form)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if not self.can_edit:
            messages.info(request, _("Expertise areas cannot be edited right now."))
            return redirect("judges:expertise")
        form = JudgeExpertiseForm(request.POST)
        if form.is_valid():
            expertise = form.save(commit=False)
            expertise.judge = self.profile
            try:
                with transaction.atomic():
                    expertise.save()
            except IntegrityError:  # uniq_judge_expertise — surfaced as a form error
                form.add_error("area", _("This expertise area has already been added."))
                messages.error(
                    request, _("The expertise area was not added — it is already on your list.")
                )
                return self._render(form)
            messages.success(request, _("Expertise added."))
            return redirect("judges:expertise")
        _report_form_errors(
            request,
            form,
            _("The expertise area was not added. Please correct the highlighted fields."),
        )
        return self._render(form)

    def _render(self, form: JudgeExpertiseForm) -> HttpResponse:
        return render(
            self.request,
            self.template_name,
            {
                "profile": self.profile,
                "form": form,
                "can_edit": self.can_edit,
                "expertises": list(self.profile.expertises.all()),
            },
        )


class ExpertiseDeleteView(JudgeRequiredMixin, View):
    """`POST /judge/expertise/<uuid:pk>/delete/`."""

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if self.profile.status not in EDITABLE_STATUSES:
            messages.info(request, _("Expertise areas cannot be edited right now."))
            return redirect("judges:expertise")
        expertise = get_object_or_404(JudgeExpertise, pk=kwargs["pk"], judge=self.profile)
        expertise.delete()
        messages.success(request, _("Expertise removed."))
        return redirect("judges:expertise")


# -- Documents ----------------------------------------------------------------


class DocumentsView(JudgeRequiredMixin, View):
    """`/judge/documents/` — list + upload; block modifications when not draft."""

    template_name = "judges/documents_list.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._judge_guard(request)
        if guard is not None:
            return guard
        self.can_edit = self.profile.status in EDITABLE_STATUSES
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = JudgeDocumentForm()
        return self._render(form)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if not self.can_edit:
            messages.info(request, _("Documents cannot be edited right now."))
            return redirect("judges:documents")
        form = JudgeDocumentForm(request.POST, request.FILES)
        if form.is_valid():
            document = form.save(commit=False)
            document.judge = self.profile
            document.save()
            messages.success(request, _("Document uploaded."))
            return redirect("judges:documents")
        _report_form_errors(
            request,
            form,
            _("The document was not uploaded. Please correct the highlighted fields."),
        )
        return self._render(form)

    def _render(self, form: JudgeDocumentForm) -> HttpResponse:
        return render(
            self.request,
            self.template_name,
            {
                "profile": self.profile,
                "form": form,
                "can_edit": self.can_edit,
                "documents": list(self.profile.documents.all()),
            },
        )


class DocumentDeleteView(JudgeRequiredMixin, View):
    """`POST /judge/documents/<uuid:pk>/delete/`."""

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if self.profile.status not in EDITABLE_STATUSES:
            messages.info(request, _("Documents cannot be edited right now."))
            return redirect("judges:documents")
        document = get_object_or_404(JudgeDocument, pk=kwargs["pk"], judge=self.profile)
        document.delete()
        messages.success(request, _("Document removed."))
        return redirect("judges:documents")


# -- Availability ---------------------------------------------------------------


class AvailabilityView(JudgeRequiredMixin, View):
    """`/judge/availability/` — allowed in any status; judges keep it current
    all season (FR-JUD-003).
    """

    template_name = "judges/availability_list.html"

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = JudgeAvailabilityForm()
        return self._render(form)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = JudgeAvailabilityForm(request.POST)
        if form.is_valid():
            availability = form.save(commit=False)
            availability.judge = self.profile
            availability.save()
            messages.success(request, _("Availability added."))
            return redirect("judges:availability")
        _report_form_errors(
            request,
            form,
            _("The availability window was not added. Please correct the highlighted fields."),
        )
        return self._render(form)

    def _render(self, form: JudgeAvailabilityForm) -> HttpResponse:
        return render(
            self.request,
            self.template_name,
            {
                "profile": self.profile,
                "form": form,
                "availability": list(self.profile.availability.all()),
            },
        )


class AvailabilityDeleteView(JudgeRequiredMixin, View):
    """`POST /judge/availability/<uuid:pk>/delete/`."""

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        availability = get_object_or_404(JudgeAvailability, pk=kwargs["pk"], judge=self.profile)
        availability.delete()
        messages.success(request, _("Availability removed."))
        return redirect("judges:availability")


# -- Submit -------------------------------------------------------------------


def _service_error_messages(exc: Exception) -> list[str]:
    if isinstance(exc, ValidationError):
        return exc.messages
    return [str(exc)]


class SubmitView(JudgeRequiredMixin, EmailVerifiedRequiredMixin, View):
    """`POST /judge/submit/` — calls `services.submit_application`, never sets
    status itself.
    """

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        try:
            services.submit_application(self.profile, actor=request.user, request=request)
        except (ValidationError, services.InvalidTransition) as exc:
            for message in _service_error_messages(exc):
                messages.error(request, message)
            return redirect("judges:dashboard")
        messages.success(request, _("Application submitted."))
        return redirect("judges:dashboard")


# -- Conflict declarations -------------------------------------------------------


class ConflictsView(JudgeRequiredMixin, View):
    """`/judge/conflicts/` — list + create declarations for the current season
    (FR-JUD-004). Confirmation is a separate POST endpoint.
    """

    template_name = "judges/conflicts_list.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._judge_guard(request)
        if guard is not None:
            return guard
        self.season = get_current_season()
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = ConflictDeclarationForm(season=self.season)
        return self._render(form)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if self.season is None:
            messages.error(request, _("No active season is configured right now."))
            return redirect("judges:conflicts")
        form = ConflictDeclarationForm(request.POST, season=self.season)
        if form.is_valid():
            declaration = form.save(commit=False)
            declaration.judge = self.profile
            declaration.season = self.season
            declaration.save()
            messages.success(request, _("Declaration created."))
            return redirect("judges:conflicts")
        _report_form_errors(
            request,
            form,
            _("The declaration was not created. Please correct the highlighted fields."),
        )
        return self._render(form)

    def _render(self, form: ConflictDeclarationForm) -> HttpResponse:
        declarations: list[ConflictDeclaration] = []
        if self.season is not None:
            declarations = list(
                ConflictDeclaration.objects.filter(
                    judge=self.profile, season=self.season
                ).select_related("team", "institution")
            )
        return render(
            self.request,
            self.template_name,
            {
                "profile": self.profile,
                "form": form,
                "season": self.season,
                "declarations": declarations,
            },
        )


class ConflictConfirmView(JudgeRequiredMixin, View):
    """`POST /judge/conflicts/<uuid:pk>/confirm/` — calls `services.confirm_declaration`."""

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        declaration = get_object_or_404(ConflictDeclaration, pk=kwargs["pk"], judge=self.profile)
        services.confirm_declaration(declaration, actor=request.user, request=request)
        messages.success(request, _("Declaration confirmed."))
        return redirect("judges:conflicts")

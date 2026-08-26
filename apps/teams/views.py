"""HTTP views for the team-facing registration UI (TZ FR-TEAM-001..009, §15.2).

Business logic (status transitions, validation) lives in `apps.teams.services` —
views only orchestrate requests/responses and call into it. Read-only aggregation
lives in `apps.teams.selectors`.
"""

from typing import Any

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import CreateView, FormView, TemplateView, UpdateView

from apps.accounts.models import Roles
from apps.accounts.services import send_verification_email
from apps.common.badges import badge
from apps.common.permissions import EmailVerifiedRequiredMixin
from apps.competitions.models import SeasonStatus
from apps.competitions.selectors import get_current_season
from apps.notifications.services import ACCOUNT, notify_user
from apps.teams import services
from apps.teams.forms import (
    ChangeRequestForm,
    CoachForm,
    MemberForm,
    RepresentativeSignupForm,
    TeamForm,
)
from apps.teams.models import Team, TeamChangeRequest, TeamMember, TeamStatus
from apps.teams.selectors import get_team_for
from apps.teams.services import MAX_MEMBERS, MIN_MEMBERS

EDITABLE_STATUSES = (TeamStatus.DRAFT, TeamStatus.NEEDS_CORRECTION)

STATUS_BADGE_CLASSES = {
    TeamStatus.DRAFT: badge("gray"),
    TeamStatus.SUBMITTED: badge("primary"),
    TeamStatus.UNDER_REVIEW: badge("amber"),
    TeamStatus.NEEDS_CORRECTION: badge("amber"),
    TeamStatus.APPROVED: badge("green"),
    TeamStatus.REJECTED: badge("red"),
    TeamStatus.WITHDRAWN: badge("gray"),
    TeamStatus.DISQUALIFIED: badge("red"),
}
DEFAULT_BADGE_CLASS = badge("gray")


def _report_form_errors(request: HttpRequest, form: Any, fallback: str) -> None:
    """Surface a rejected form through `messages`.

    Non-field errors carry the precise reason (no open season, duplicate
    application, ...) so they are relayed verbatim; field errors are already
    rendered next to their inputs, so those fall back to `fallback`.
    """
    errors = form.non_field_errors()
    for error in errors:
        messages.error(request, error)
    if not errors:
        messages.error(request, fallback)


# -- Public sign-up -----------------------------------------------------------


class RepresentativeSignupView(FormView):
    """Public sign-up for a team representative (FR-TEAM-001)."""

    template_name = "teams/signup.html"
    form_class = RepresentativeSignupForm

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season = get_current_season()
        context["season"] = season
        # Registration-window enforcement happens at submission time, not sign-up;
        # this is an informational banner only.
        context["registration_closed_notice"] = (
            season is None or season.status != SeasonStatus.REGISTRATION_OPEN
        )
        return context

    def form_valid(self, form: RepresentativeSignupForm) -> HttpResponse:
        user = form.save()
        # Signing up does not require confirming the email address first — the
        # account goes straight into its cabinet; only SUBMITTING the
        # application is gated on confirmation (FR-AUTH-002). A person who
        # mistyped their address can therefore still get in and correct it.
        # `backend=` is required: AUTHENTICATION_BACKENDS holds two backends
        # (axes + ModelBackend) and `login()` cannot pick one on its own.
        login(self.request, user, backend="django.contrib.auth.backends.ModelBackend")
        notify_user(
            user,
            _("Welcome to the International Digital Law Moot"),
            _("Your account has been created. Complete your team application here."),
            url=reverse("teams:dashboard"),
            notification_type=ACCOUNT,
        )
        # Never raises — a dead relay must not turn a successful sign-up into
        # a 500; the cabinet has a "send it again" button either way.
        send_verification_email(user, request=self.request)
        # The address is named on purpose: it is the last moment a typo is
        # still cheap to notice, and the person is looking at the screen.
        messages.success(
            self.request,
            _("Your account has been created. We sent a confirmation link to %(email)s.")
            % {"email": user.email},
        )
        return redirect("teams:dashboard")

    def form_invalid(self, form: RepresentativeSignupForm) -> HttpResponse:
        _report_form_errors(
            self.request,
            form,
            _("Your account was not created. Please correct the highlighted fields."),
        )
        return super().form_invalid(form)


# -- Cabinet access control -----------------------------------------------------


class RepresentativeRequiredMixin(LoginRequiredMixin):
    """CBV mixin: only team representatives may access `/team/*` views.

    - Anonymous users are redirected to login (standard `LoginRequiredMixin`).
    - Authenticated users with a role other than `Roles.TEAM` get a 403 (permission
      checks always happen server-side — TZ security invariant #3).

    There is no verification gate here: reaching the cabinet does not require
    confirming the email address first (`docs/tz-chetlashish.md`).
    """

    def _representative_guard(self, request: HttpRequest) -> HttpResponse | None:
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if request.user.role != Roles.TEAM:
            raise PermissionDenied
        return None

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._representative_guard(request)
        if guard is not None:
            return guard
        return super().dispatch(request, *args, **kwargs)


# -- Dashboard ------------------------------------------------------------------


def _build_checklist(team: Team, active_members: list[TeamMember]) -> list[dict[str, Any]]:
    member_count = len(active_members)
    has_coach = hasattr(team, "coach")
    docs_ok = member_count > 0 and all(m.student_document for m in active_members)
    # Bandlar VAZIFA sifatida yoziladi, tugallangan ish sifatida emas — sabab
    # `apps/judges/views.py` dagi `_build_checklist` izohida.
    return [
        {
            "label": _("Fill in the team info"),
            "done": bool(team.institution_id and team.name),
        },
        {
            "label": _("Members (%(min)s–%(max)s)") % {"min": MIN_MEMBERS, "max": MAX_MEMBERS},
            "done": MIN_MEMBERS <= member_count <= MAX_MEMBERS,
        },
        {"label": _("Add a coach"), "done": has_coach},
        {"label": _("Upload member documents"), "done": docs_ok},
        {"label": _("Submit application"), "done": team.status != TeamStatus.DRAFT},
    ]


class TeamDashboardView(RepresentativeRequiredMixin, TemplateView):
    """The team cabinet hub (TZ §15.2)."""

    template_name = "teams/dashboard.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season = get_current_season()
        team = get_team_for(self.request.user, season) if season else None
        context["season"] = season
        context["team"] = team
        if team is not None:
            active_members = [m for m in team.members.all() if m.is_active]
            context["checklist"] = _build_checklist(team, active_members)
            context["status_badge_class"] = STATUS_BADGE_CLASSES.get(
                team.status, DEFAULT_BADGE_CLASS
            )
            context["status_label"] = team.get_status_display()
            context["can_edit"] = team.status in EDITABLE_STATUSES
        return context


# -- Team profile (create / edit) -----------------------------------------------


class TeamCreateView(RepresentativeRequiredMixin, CreateView):
    """`/team/apply/` — one application per representative per season."""

    model = Team
    form_class = TeamForm
    template_name = "teams/team_form.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._representative_guard(request)
        if guard is not None:
            return guard
        self.season = get_current_season()
        if self.season is not None and get_team_for(request.user, self.season) is not None:
            messages.info(request, _("You already have a team application for this season."))
            return redirect("teams:dashboard")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["is_create"] = True
        context["season"] = self.season
        return context

    def form_valid(self, form: TeamForm) -> HttpResponse:
        if self.season is None:
            form.add_error(None, _("No active season is open for registration right now."))
            return self.form_invalid(form)
        form.instance.representative_user = self.request.user
        form.instance.season = self.season
        try:
            with transaction.atomic():
                self.object = form.save()
        except IntegrityError:
            form.add_error(None, _("You already have a team application for this season."))
            return self.form_invalid(form)
        messages.success(self.request, _("Application created. Add your team members next."))
        return redirect("teams:dashboard")

    def form_invalid(self, form: TeamForm) -> HttpResponse:
        _report_form_errors(
            self.request,
            form,
            _("The team application was not created. Please correct the highlighted fields."),
        )
        return super().form_invalid(form)


class TeamUpdateView(RepresentativeRequiredMixin, UpdateView):
    """`/team/edit/` — only while the application is editable (FR-TEAM-007)."""

    model = Team
    form_class = TeamForm
    template_name = "teams/team_form.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._representative_guard(request)
        if guard is not None:
            return guard
        season = get_current_season()
        self.team = get_team_for(request.user, season) if season else None
        if self.team is None:
            messages.info(request, _("Create your team application first."))
            return redirect("teams:apply")
        if self.team.status not in EDITABLE_STATUSES:
            messages.info(request, _("This application can no longer be edited."))
            return redirect("teams:dashboard")
        return super().dispatch(request, *args, **kwargs)

    def get_object(self, queryset: Any = None) -> Team:
        return self.team

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["is_create"] = False
        return context

    def form_invalid(self, form: TeamForm) -> HttpResponse:
        _report_form_errors(
            self.request,
            form,
            _("The team application was not updated. Please correct the highlighted fields."),
        )
        return super().form_invalid(form)

    def get_success_url(self) -> str:
        messages.success(self.request, _("Application updated."))
        return reverse("teams:dashboard")


# -- Members ----------------------------------------------------------------


class MembersListView(RepresentativeRequiredMixin, TemplateView):
    """`/team/members/` — list, with add/edit/deactivate entry points."""

    template_name = "teams/members_list.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._representative_guard(request)
        if guard is not None:
            return guard
        season = get_current_season()
        self.team = get_team_for(request.user, season) if season else None
        if self.team is None:
            messages.info(request, _("Create your team application first."))
            return redirect("teams:apply")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["team"] = self.team
        context["members"] = [m for m in self.team.members.all() if m.is_active]
        context["can_edit"] = self.team.status in EDITABLE_STATUSES
        context["min_members"] = MIN_MEMBERS
        context["max_members"] = MAX_MEMBERS
        return context


class MemberCreateView(RepresentativeRequiredMixin, CreateView):
    """`/team/members/add/`."""

    model = TeamMember
    form_class = MemberForm
    template_name = "teams/member_form.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._representative_guard(request)
        if guard is not None:
            return guard
        season = get_current_season()
        self.team = get_team_for(request.user, season) if season else None
        if self.team is None:
            messages.info(request, _("Create your team application first."))
            return redirect("teams:apply")
        if self.team.status not in EDITABLE_STATUSES:
            messages.info(request, _("Members cannot be edited right now."))
            return redirect("teams:members")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["team"] = self.team
        context["is_create"] = True
        return context

    def form_valid(self, form: MemberForm) -> HttpResponse:
        form.instance.team = self.team
        response = super().form_valid(form)
        messages.success(self.request, _("Member added."))
        return response

    def form_invalid(self, form: MemberForm) -> HttpResponse:
        _report_form_errors(
            self.request,
            form,
            _("The member was not added. Please correct the highlighted fields."),
        )
        return super().form_invalid(form)

    def get_success_url(self) -> str:
        return reverse("teams:members")


class MemberUpdateView(RepresentativeRequiredMixin, UpdateView):
    """`/team/members/<uuid:pk>/edit/`."""

    model = TeamMember
    form_class = MemberForm
    template_name = "teams/member_form.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._representative_guard(request)
        if guard is not None:
            return guard
        season = get_current_season()
        self.team = get_team_for(request.user, season) if season else None
        if self.team is None:
            raise Http404(_("No team application found."))
        if self.team.status not in EDITABLE_STATUSES:
            messages.info(request, _("Members cannot be edited right now."))
            return redirect("teams:members")
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self) -> Any:
        # Scoped to the caller's own team — a rep cannot reach another team's member
        # even by guessing a UUID.
        return TeamMember.objects.filter(team=self.team)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["team"] = self.team
        context["is_create"] = False
        return context

    def form_invalid(self, form: MemberForm) -> HttpResponse:
        _report_form_errors(
            self.request,
            form,
            _("The member was not updated. Please correct the highlighted fields."),
        )
        return super().form_invalid(form)

    def get_success_url(self) -> str:
        messages.success(self.request, _("Member updated."))
        return reverse("teams:members")


class MemberDeactivateView(RepresentativeRequiredMixin, View):
    """`POST /team/members/<uuid:pk>/remove/` — soft-deletes (`is_active=False`)."""

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        season = get_current_season()
        team = get_team_for(request.user, season) if season else None
        if team is None:
            raise Http404(_("No team application found."))
        if team.status not in EDITABLE_STATUSES:
            messages.info(request, _("Members cannot be edited right now."))
            return redirect("teams:members")
        member = get_object_or_404(TeamMember, pk=kwargs["pk"], team=team)
        member.is_active = False
        member.save(update_fields=["is_active", "updated_at"])
        messages.success(request, _("Member removed."))
        return redirect("teams:members")


# -- Coach ------------------------------------------------------------------


class CoachView(RepresentativeRequiredMixin, View):
    """`/team/coach/` — create-or-update the team's single coach (FR-TEAM-003)."""

    template_name = "teams/coach_form.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._representative_guard(request)
        if guard is not None:
            return guard
        season = get_current_season()
        self.team = get_team_for(request.user, season) if season else None
        if self.team is None:
            messages.info(request, _("Create your team application first."))
            return redirect("teams:apply")
        self.can_edit = self.team.status in EDITABLE_STATUSES
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        coach = getattr(self.team, "coach", None)
        form = CoachForm(instance=coach)
        return self._render(form)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if not self.can_edit:
            messages.info(request, _("The coach cannot be edited right now."))
            return redirect("teams:dashboard")
        coach = getattr(self.team, "coach", None)
        form = CoachForm(request.POST, instance=coach)
        if form.is_valid():
            coach = form.save(commit=False)
            coach.team = self.team
            coach.save()
            messages.success(request, _("Coach saved."))
            return redirect("teams:dashboard")
        _report_form_errors(
            request,
            form,
            _("The coach was not saved. Please correct the highlighted fields."),
        )
        return self._render(form)

    def _render(self, form: CoachForm) -> HttpResponse:
        return render(
            self.request,
            self.template_name,
            {"team": self.team, "form": form, "can_edit": self.can_edit},
        )


# -- Submit -------------------------------------------------------------------


def _service_error_messages(exc: Exception) -> list[str]:
    if isinstance(exc, ValidationError):
        return exc.messages
    return [str(exc)]


class SubmitView(RepresentativeRequiredMixin, EmailVerifiedRequiredMixin, View):
    """`POST /team/submit/` — calls `services.submit_team`, never sets status itself."""

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        season = get_current_season()
        team = get_team_for(request.user, season) if season else None
        if team is None:
            raise Http404(_("No team application found."))
        try:
            services.submit_team(team, actor=request.user, request=request)
        except (ValidationError, services.InvalidTransition) as exc:
            for message in _service_error_messages(exc):
                messages.error(request, message)
            return redirect("teams:dashboard")
        messages.success(request, _("Application submitted"))
        return redirect("teams:dashboard")


# -- Change requests ------------------------------------------------------------


class ChangeRequestListView(RepresentativeRequiredMixin, TemplateView):
    """`/team/change-requests/` — only for approved teams (FR-TEAM-009)."""

    template_name = "teams/change_requests_list.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._representative_guard(request)
        if guard is not None:
            return guard
        season = get_current_season()
        self.team = get_team_for(request.user, season) if season else None
        if self.team is None or self.team.status != TeamStatus.APPROVED:
            messages.info(request, _("Change requests are only available for approved teams."))
            return redirect("teams:dashboard")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["team"] = self.team
        context["change_requests"] = list(self.team.change_requests.all())
        return context


class ChangeRequestCreateView(RepresentativeRequiredMixin, CreateView):
    """`/team/change-requests/new/` — only for approved teams (FR-TEAM-009)."""

    model = TeamChangeRequest
    form_class = ChangeRequestForm
    template_name = "teams/change_request_form.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._representative_guard(request)
        if guard is not None:
            return guard
        season = get_current_season()
        self.team = get_team_for(request.user, season) if season else None
        if self.team is None or self.team.status != TeamStatus.APPROVED:
            messages.info(request, _("Change requests are only available for approved teams."))
            return redirect("teams:dashboard")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["team"] = self.team
        return context

    def form_valid(self, form: ChangeRequestForm) -> HttpResponse:
        form.instance.team = self.team
        form.instance.requested_by = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, _("Change request submitted."))
        return response

    def form_invalid(self, form: ChangeRequestForm) -> HttpResponse:
        _report_form_errors(
            self.request,
            form,
            _("The change request was not submitted. Please correct the highlighted fields."),
        )
        return super().form_invalid(form)

    def get_success_url(self) -> str:
        return reverse("teams:change-requests")

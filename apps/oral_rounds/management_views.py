"""Admin-facing oral-rounds management UI (TZ FR-RND-001..006, FR-OEV-003,004,
PLAN task 63-ish — see written_evaluations/cases equivalents for the pattern).

New file — apps/oral_rounds/{models,services,views,urls,selectors}.py and
templates/oral_rounds/ (participant side) are owned by another agent and are
left untouched. Every view enforces server-side permission checks via
RoleRequiredMixin (TZ §18.2 — hiding a button is not protection). Every
mutation that has a corresponding service (pairing generation, judge
assignment, timers, operator token, finalization) goes through
`apps.oral_rounds.services` — this module never mutates those fields
directly. Stage/Venue metadata and round scheduling have no service (plain
CRUD, mirroring apps/cases/management_views.py's case-file handling) and are
saved directly through their ModelForms. Removing a judge from a round also
has no service; it is a plain delete, audited here directly per the brief.
"""

from __future__ import annotations

import uuid
from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, QuerySet
from django.http import HttpRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.accounts.models import Roles
from apps.audit.services import log_action
from apps.common.permissions import RoleRequiredMixin
from apps.competitions.models import Season
from apps.competitions.selectors import get_current_season
from apps.oral_rounds import services
from apps.oral_rounds.management_forms import (
    FinalizeRoundForm,
    RoundCreateForm,
    RoundScheduleForm,
    SeedPairingForm,
    StageForm,
    VenueForm,
)
from apps.oral_rounds.models import (
    OralRound,
    PairingMethod,
    RoundJudge,
    RoundStage,
    RoundStatus,
    Venue,
)
from apps.teams.models import Team

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)


class ManagementRoleMixin(RoleRequiredMixin):
    allowed_roles = MANAGEMENT_ROLES


def _error_text(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        return " ".join(exc.messages)
    return str(exc)


def _form_error_text(form) -> str:
    parts = []
    for field, errors in form.errors.items():
        label = _("General") if field == "__all__" else field
        parts.append(f"{label}: {' '.join(errors)}")
    return " ".join(parts) or _("Invalid input.")


def _resolve_season(request: HttpRequest) -> Season | None:
    """Explicit `?season=`/POSTed `season` wins; otherwise the current season."""
    season_id = (request.POST.get("season") or request.GET.get("season") or "").strip()
    if season_id:
        return Season.objects.filter(pk=season_id).first()
    return get_current_season()


def _stages_url(season: Season | None) -> str:
    url = reverse("rounds_mgmt:stages")
    return f"{url}?season={season.pk}" if season else url


def _rounds_url(season: Season | None) -> str:
    url = reverse("rounds_mgmt:rounds")
    return f"{url}?season={season.pk}" if season else url


def _venues_url() -> str:
    return reverse("rounds_mgmt:venues")


# -- Stages (FR-RND-001) -------------------------------------------------------------


class StageListView(ManagementRoleMixin, ListView):
    """List of a season's stages + the inline create/edit `StageForm` (no
    separate stage_form.html — the form lives on this page)."""

    model = RoundStage
    template_name = "management/oral_rounds/stages.html"
    context_object_name = "stages"

    def get_queryset(self) -> QuerySet:
        season = _resolve_season(self.request)
        if season is None:
            return RoundStage.objects.none()
        return (
            RoundStage.objects.filter(season=season)
            .annotate(rounds_count=Count("rounds", distinct=True))
            .order_by("order")
        )

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season = _resolve_season(self.request)
        context["seasons"] = Season.objects.order_by("-year")
        context["selected_season"] = str(season.pk) if season else ""

        editing = None
        edit_pk = self.request.GET.get("edit", "").strip()
        if edit_pk and season is not None:
            try:
                uuid.UUID(edit_pk)
            except ValueError:
                editing = None
            else:
                editing = RoundStage.objects.filter(pk=edit_pk, season=season).first()
        context["editing_stage"] = editing
        context["stage_form"] = StageForm(instance=editing)
        return context


class StageCreateView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest) -> HttpResponseRedirect:
        season = _resolve_season(request)
        if season is None:
            messages.error(request, _("Select a season first."))
            return redirect("rounds_mgmt:stages")
        form = StageForm(request.POST)
        if not form.is_valid():
            messages.error(request, _form_error_text(form))
            return redirect(_stages_url(season))
        stage = form.save(commit=False)
        stage.season = season
        stage.save()
        messages.success(request, _('Stage "%(name)s" created.') % {"name": stage.name})
        return redirect(_stages_url(season))


class StageUpdateView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        stage = get_object_or_404(RoundStage, pk=pk)
        form = StageForm(request.POST, instance=stage)
        if not form.is_valid():
            messages.error(request, _form_error_text(form))
            return redirect(f"{_stages_url(stage.season)}&edit={pk}")
        form.save()
        messages.success(request, _('Stage "%(name)s" updated.') % {"name": stage.name})
        return redirect(_stages_url(stage.season))


class StageGenerateRandomView(ManagementRoleMixin, View):
    """FR-RND-002: only meaningful for stages using the random pairing method."""

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        stage = get_object_or_404(RoundStage, pk=pk)
        redirect_url = _stages_url(stage.season)
        if stage.pairing_method != PairingMethod.RANDOM:
            messages.error(request, _("This stage is not configured for random pairing."))
            return redirect(redirect_url)
        try:
            report = services.generate_qualifying_pairings(
                stage, actor=request.user, request=request
            )
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(
                request, _("Generated %(count)s round(s).") % {"count": report["created"]}
            )
            if report["unpaired"]:
                messages.warning(
                    request,
                    _("Unpaired (odd team out): %(teams)s")
                    % {"teams": ", ".join(report["unpaired"])},
                )
        return redirect(redirect_url)


class StageGenerateSeedView(ManagementRoleMixin, View):
    """FR-RND-003: pasted ranked anonymous codes -> resolved to teams -> seeded pairing."""

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        stage = get_object_or_404(RoundStage, pk=pk)
        redirect_url = _stages_url(stage.season)
        if stage.pairing_method != PairingMethod.SEED:
            messages.error(request, _("This stage is not configured for seeded pairing."))
            return redirect(redirect_url)
        form = SeedPairingForm(request.POST)
        if not form.is_valid():
            messages.error(request, _form_error_text(form))
            return redirect(redirect_url)

        codes = form.cleaned_data["ranked_codes"]
        teams_by_code = {
            team.anonymous_code: team
            for team in Team.objects.filter(season=stage.season, anonymous_code__in=codes)
        }
        missing = [code for code in codes if code not in teams_by_code]
        if missing:
            messages.error(
                request, _("Unknown team code(s): %(codes)s") % {"codes": ", ".join(missing)}
            )
            return redirect(redirect_url)

        ranked_ids = [teams_by_code[code].pk for code in codes]
        try:
            report = services.generate_seeded_pairings(
                stage, ranked_ids, actor=request.user, request=request
            )
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(
                request, _("Generated %(count)s round(s).") % {"count": report["created"]}
            )
        return redirect(redirect_url)


# -- Rounds (FR-RND-004) --------------------------------------------------------------


class RoundListView(ManagementRoleMixin, ListView):
    model = OralRound
    template_name = "management/oral_rounds/rounds.html"
    context_object_name = "rounds"

    def get_queryset(self) -> QuerySet:
        season = _resolve_season(self.request)
        if season is None:
            return OralRound.objects.none()
        queryset = (
            OralRound.objects.filter(stage__season=season)
            .select_related("stage", "venue", "claimant_team", "respondent_team", "winner_team")
            .annotate(judges_count=Count("judges", distinct=True))
        )
        stage_id = self.request.GET.get("stage", "").strip()
        if stage_id:
            queryset = queryset.filter(stage_id=stage_id)
        status = self.request.GET.get("status", "").strip()
        if status:
            queryset = queryset.filter(status=status)
        return queryset.order_by("stage__order", "round_number")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season = _resolve_season(self.request)
        context["seasons"] = Season.objects.order_by("-year")
        context["selected_season"] = str(season.pk) if season else ""
        context["stages"] = (
            RoundStage.objects.filter(season=season).order_by("order")
            if season is not None
            else RoundStage.objects.none()
        )
        context["selected_stage"] = self.request.GET.get("stage", "")
        context["status_choices"] = RoundStatus.choices
        context["selected_status"] = self.request.GET.get("status", "")
        return context


class RoundCreateView(ManagementRoleMixin, CreateView):
    """FR-RND-001 manual pairing method — admin manually pairs two teams."""

    model = OralRound
    form_class = RoundCreateForm
    template_name = "management/oral_rounds/round_form.html"
    context_object_name = "round"

    def get_form_kwargs(self) -> dict[str, Any]:
        kwargs = super().get_form_kwargs()
        kwargs["season"] = _resolve_season(self.request)
        return kwargs

    def get_initial(self) -> dict[str, Any]:
        initial = super().get_initial()
        stage_id = self.request.GET.get("stage", "").strip()
        if stage_id:
            initial["stage"] = stage_id
        return initial

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season = _resolve_season(self.request)
        context["selected_season"] = str(season.pk) if season else ""
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, _("Round created."))
        return response

    def get_success_url(self) -> str:
        return reverse("rounds_mgmt:round", kwargs={"pk": self.object.pk})


class RoundDetailView(ManagementRoleMixin, DetailView):
    model = OralRound
    template_name = "management/oral_rounds/round_detail.html"
    context_object_name = "round"

    def get_queryset(self) -> QuerySet:
        return OralRound.objects.select_related(
            "stage__season", "venue", "claimant_team", "respondent_team", "winner_team"
        )

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        oral_round: OralRound = self.object
        context["schedule_form"] = RoundScheduleForm(
            instance=oral_round, season=oral_round.stage.season
        )
        context["judges"] = oral_round.judges.select_related("judge__user").order_by(
            "-is_presiding"
        )
        context["timers"] = [
            {"timer": timer, "elapsed": services.elapsed_seconds(timer)}
            for timer in oral_round.timers.all()
        ]
        context["claimant_average"] = services.round_team_average(
            oral_round, oral_round.claimant_team
        )
        context["respondent_average"] = services.round_team_average(
            oral_round, oral_round.respondent_team
        )
        context["suggested_winner"] = services.suggest_winner(oral_round)
        context["finalize_form"] = FinalizeRoundForm(oral_round=oral_round)
        return context


class RoundScheduleView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        oral_round = get_object_or_404(OralRound.objects.select_related("stage__season"), pk=pk)
        form = RoundScheduleForm(request.POST, instance=oral_round, season=oral_round.stage.season)
        if not form.is_valid():
            messages.error(request, _form_error_text(form))
        else:
            form.save()
            messages.success(request, _("Round schedule updated."))
        return redirect("rounds_mgmt:round", pk=pk)


class RoundAssignJudgesView(ManagementRoleMixin, View):
    """FR-RND-006: odd panel size, conflict-free, workload-balanced assignment."""

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        oral_round = get_object_or_404(OralRound, pk=pk)
        try:
            created = services.assign_round_judges(oral_round, actor=request.user, request=request)
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            if created:
                messages.success(
                    request, _("Assigned %(count)s judge(s).") % {"count": len(created)}
                )
            else:
                messages.info(request, _("This round already has its full judge panel."))
        return redirect("rounds_mgmt:round", pk=pk)


class RoundJudgeRemoveView(ManagementRoleMixin, View):
    """Plain delete — no service owns this; audited directly per the brief."""

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        round_judge = get_object_or_404(
            RoundJudge.objects.select_related("oral_round", "judge__user"), pk=pk
        )
        round_pk = round_judge.oral_round_id
        judge_phone = round_judge.judge.user.phone
        judge_phone_display = round_judge.judge.user.phone_display
        log_action(
            actor=request.user,
            action="rounds.judge_removed",
            obj=round_judge.oral_round,
            after={"judge": judge_phone},
            request=request,
        )
        round_judge.delete()
        messages.success(
            request,
            _("Removed judge %(phone)s from the round.") % {"phone": judge_phone_display},
        )
        return redirect("rounds_mgmt:round", pk=round_pk)


class RoundCreateTimersView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        oral_round = get_object_or_404(OralRound, pk=pk)
        timers = services.create_timers(oral_round)
        messages.success(request, _("Timers ready (%(count)s segments).") % {"count": len(timers)})
        return redirect("rounds_mgmt:round", pk=pk)


class RoundOperatorLinkView(ManagementRoleMixin, View):
    """Section 6.6: the raw one-time operator token is shown once, right here.

    The operator page itself ("/timer/<round_pk>/<raw_token>/") is owned by
    the participant-side agent; only the path string is referenced here.
    """

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        oral_round = get_object_or_404(OralRound, pk=pk)
        raw = services.issue_operator_token(oral_round, actor=request.user, request=request)
        operator_url = request.build_absolute_uri(f"/timer/{oral_round.pk}/{raw}/")
        messages.success(
            request,
            _("Operator link issued — copy it now, it will not be shown again: %(url)s")
            % {"url": operator_url},
        )
        return redirect("rounds_mgmt:round", pk=pk)


class RoundFinalizeView(ManagementRoleMixin, View):
    """FR-OEV-004: admin confirms (or overrides) the winner."""

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        oral_round = get_object_or_404(OralRound, pk=pk)
        form = FinalizeRoundForm(request.POST, oral_round=oral_round)
        if not form.is_valid():
            messages.error(request, _form_error_text(form))
            return redirect("rounds_mgmt:round", pk=pk)
        try:
            services.finalize_round(
                oral_round,
                actor=request.user,
                winner=form.cleaned_data.get("winner"),
                request=request,
            )
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Round finalized."))
        return redirect("rounds_mgmt:round", pk=pk)


# -- Venues (FR-RND-005) --------------------------------------------------------------


class VenueListView(ManagementRoleMixin, ListView):
    model = Venue
    template_name = "management/oral_rounds/venues.html"
    context_object_name = "venues"

    def get_queryset(self) -> QuerySet:
        season = _resolve_season(self.request)
        if season is None:
            return Venue.objects.none()
        return Venue.objects.filter(season=season).order_by("name")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season = _resolve_season(self.request)
        context["seasons"] = Season.objects.order_by("-year")
        context["selected_season"] = str(season.pk) if season else ""
        return context


class VenueCreateView(ManagementRoleMixin, CreateView):
    model = Venue
    form_class = VenueForm
    template_name = "management/oral_rounds/venue_form.html"
    context_object_name = "venue"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season = _resolve_season(self.request)
        context["selected_season"] = str(season.pk) if season else ""
        return context

    def form_valid(self, form):
        season = _resolve_season(self.request)
        if season is None:
            messages.error(self.request, _("Select a season first."))
            return redirect(_venues_url())
        form.instance.season = season
        response = super().form_valid(form)
        messages.success(self.request, _('Venue "%(name)s" created.') % {"name": self.object.name})
        return response

    def get_success_url(self) -> str:
        return f"{_venues_url()}?season={self.object.season_id}"


class VenueUpdateView(ManagementRoleMixin, UpdateView):
    model = Venue
    form_class = VenueForm
    template_name = "management/oral_rounds/venue_form.html"
    context_object_name = "venue"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["selected_season"] = str(self.object.season_id)
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, _('Venue "%(name)s" updated.') % {"name": self.object.name})
        return response

    def get_success_url(self) -> str:
        return f"{_venues_url()}?season={self.object.season_id}"

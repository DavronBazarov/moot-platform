"""HTTP views for the participant-facing oral rounds UI (TZ §6.6, FR-TIM-001..004,
FR-OEV-001..002, §15.2, §15.3).

Business logic (timer transitions, token verification, score validation and
locking) lives in `apps.oral_rounds.services` — views only orchestrate the
request/response cycle and call into it. Read-only aggregation lives in
`apps.oral_rounds.selectors`.

CRITICAL (TZ §6.6, security invariant #1): the operator page and its JSON
endpoints must NEVER render or return a team's real name/institution — only
`anonymous_code` — and the operator must never see anything besides the timer
itself. The judge-facing pages follow the same rule for team identity, but DO
show team member first/last names for speaker scoring (TZ FR-OEV-002 — the
speaker view is inherently identity-visible during oral rounds; this is by
design, not a leak).
"""

import json
from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.decorators import method_decorator
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import TemplateView

from apps.competitions.selectors import get_current_season
from apps.judges.views import JudgeRequiredMixin
from apps.oral_rounds import selectors, services
from apps.oral_rounds.forms import OralEvaluationForm, SpeakerScoreFormSet
from apps.oral_rounds.models import (
    ORAL_CRITERIA_MAX,
    OralEvaluation,
    OralRound,
    RoundStatus,
    TimerStatus,
)
from apps.teams.models import Team, TeamMember
from apps.teams.selectors import get_team_for
from apps.teams.views import RepresentativeRequiredMixin

# Kalitlar barqaror kod bo'lishi SHART: tarjima qilingan matn kalit sifatida
# ishlatilsa, lug'at import paytidagi til bilan quriladi va so'rov paytida
# boshqa tilda qidirilib KeyError beradi. Shablon ham shu kodlar bilan solishtiradi.
EVAL_STATUS_NOT_STARTED = "not_started"
EVAL_STATUS_IN_PROGRESS = "in_progress"
EVAL_STATUS_SUBMITTED = "submitted"

EVAL_STATUS_LABELS = {
    EVAL_STATUS_NOT_STARTED: gettext_lazy("Not started"),
    EVAL_STATUS_IN_PROGRESS: gettext_lazy("In progress"),
    EVAL_STATUS_SUBMITTED: gettext_lazy("Submitted"),
}


def _format_mmss(total_seconds: int) -> str:
    total_seconds = max(0, int(total_seconds))
    minutes, seconds = divmod(total_seconds, 60)
    return f"{minutes}:{seconds:02d}"


# -- Timer operator (§6.6, FR-TIM-001..004) --------------------------------------
#
# CSRF note: `OperatorStateView` and `OperatorActionView` are exempted below.
# This page has no Django session/login at all — the operator is an anonymous
# volunteer or secretary who was handed a link (§6.6), not an authenticated
# user, so there is no session cookie for `CsrfViewMiddleware` to protect and
# nowhere to render a `{% csrf_token %}` tag tied to a session. Possession of a
# valid, unexpired `token` — verified with `services.verify_operator_token` on
# *every* request below — IS the authentication and authorization here.


class OperatorView(View):
    """`GET /timer/<round_id>/<token>/` — the standalone timer page.

    Per §6.6, the operator sees ONLY the timer: no team names, no links to any
    other page, no site navigation. This template intentionally does not
    extend `base.html`.
    """

    template_name = "oral_rounds/operator.html"

    def get(self, request: HttpRequest, round_id: str, token: str) -> HttpResponse:
        oral_round = get_object_or_404(
            OralRound.objects.select_related("stage", "claimant_team", "respondent_team"),
            pk=round_id,
        )
        if not services.verify_operator_token(oral_round, token):
            return render(request, self.template_name, {"denied": True}, status=403)

        # Idempotent safety net: ensures the 4 standard segments exist even if
        # the round-setup step (owned by the management app) has not created
        # them yet — `create_timers` uses `get_or_create` per segment.
        services.create_timers(oral_round)

        state = selectors.round_state_json(oral_round)
        segments = [
            {
                **row,
                "remaining_display": _format_mmss(row["remaining"]),
                "allocated_display": _format_mmss(row["allocated_seconds"]),
                # Ko'rinadigan matn tarjima qilinadi; `status` kodi JS mantig'i uchun xom qoladi
                "status_label": TimerStatus(row["status"]).label,
            }
            for row in state["segments"]
        ]
        return render(
            request,
            self.template_name,
            {
                "denied": False,
                "oral_round": oral_round,
                "token": token,
                "segments": segments,
            },
        )


@method_decorator(csrf_exempt, name="dispatch")
class OperatorStateView(View):
    """`GET /timer/<round_id>/<token>/state/` — polled every 2s (FR-TIM-004)."""

    def get(self, request: HttpRequest, round_id: str, token: str) -> JsonResponse:
        oral_round = get_object_or_404(OralRound, pk=round_id)
        if not services.verify_operator_token(oral_round, token):
            return JsonResponse({"error": _("Invalid or expired token.")}, status=403)
        return JsonResponse(selectors.round_state_json(oral_round))


@method_decorator(csrf_exempt, name="dispatch")
class OperatorActionView(View):
    """`POST /timer/<round_id>/<token>/action/` — Start/Pause/Resume/Finish/Reset."""

    def post(self, request: HttpRequest, round_id: str, token: str) -> JsonResponse:
        oral_round = get_object_or_404(OralRound, pk=round_id)
        if not services.verify_operator_token(oral_round, token):
            return JsonResponse({"error": _("Invalid or expired token.")}, status=403)

        try:
            payload = json.loads(request.body or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": _("Invalid request body.")}, status=400)

        segment = payload.get("segment")
        action = payload.get("action")
        timer = oral_round.timers.filter(segment=segment).first()
        if timer is None:
            return JsonResponse({"error": _("Unknown timer segment.")}, status=400)

        try:
            services.timer_action(timer, action, operator=oral_round.operator_name or "operator")
        except ValidationError as exc:
            return JsonResponse({"error": "; ".join(exc.messages)}, status=400)

        return JsonResponse(selectors.round_state_json(oral_round))


# -- Judge oral evaluation (TZ §15.3, FR-OEV-001..002) ---------------------------


class JudgeRoundsListView(JudgeRequiredMixin, TemplateView):
    """`/judge/rounds/` — every oral round this judge is on the panel for."""

    template_name = "oral_rounds/judge_rounds.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        rows = []
        for oral_round in selectors.judge_rounds(self.profile):
            evaluations = {
                evaluation.team_id: evaluation
                for evaluation in OralEvaluation.objects.filter(
                    oral_round=oral_round, judge=self.profile
                )
            }
            teams = []
            for team in (oral_round.claimant_team, oral_round.respondent_team):
                evaluation = evaluations.get(team.pk)
                if evaluation is not None and evaluation.is_submitted:
                    status = EVAL_STATUS_SUBMITTED
                elif evaluation is not None:
                    status = EVAL_STATUS_IN_PROGRESS
                else:
                    status = EVAL_STATUS_NOT_STARTED
                teams.append(
                    {
                        "team": team,
                        "status": status,
                        "status_label": EVAL_STATUS_LABELS[status],
                    }
                )
            rows.append({"round": oral_round, "teams": teams})
        context["rows"] = rows
        return context


class JudgeEvaluateView(JudgeRequiredMixin, View):
    """`/judge/rounds/<uuid:pk>/evaluate/<uuid:team_id>/` — the oral score sheet.

    Only a judge assigned to the round's panel may open it, and only for one
    of that round's two teams — anyone else (or any other team id) gets a 404,
    so a guessed UUID never leaks whether a round/team exists (TZ security
    invariant #3, same rule as `written_evaluations.views.EvaluationView`).
    """

    template_name = "oral_rounds/judge_evaluate.html"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        guard = self._judge_guard(request)
        if guard is not None:
            return guard
        self.oral_round = get_object_or_404(
            OralRound.objects.select_related("stage", "claimant_team", "respondent_team"),
            pk=kwargs["pk"],
            judges__judge=self.profile,
        )
        self.team = get_object_or_404(Team, pk=kwargs["team_id"])
        round_team_ids = (self.oral_round.claimant_team_id, self.oral_round.respondent_team_id)
        if self.team.pk not in round_team_ids:
            raise Http404
        self.members = list(self.team.members.filter(is_active=True))
        self.evaluation = OralEvaluation.objects.filter(
            oral_round=self.oral_round, judge=self.profile, team=self.team
        ).first()
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if self.evaluation is not None and self.evaluation.is_submitted:
            return self._render_readonly()
        form = OralEvaluationForm()
        formset = SpeakerScoreFormSet(
            form_kwargs={"members_queryset": TeamMember.objects.filter(team=self.team)},
            initial=[{"team_member": member.pk, "eligible": True} for member in self.members],
        )
        return self._render_form(form, formset)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if self.evaluation is not None and self.evaluation.is_submitted:
            messages.info(request, _("This evaluation has already been submitted."))
            return self._render_readonly()

        form = OralEvaluationForm(request.POST)
        formset = SpeakerScoreFormSet(
            request.POST,
            form_kwargs={"members_queryset": TeamMember.objects.filter(team=self.team)},
        )
        if not (form.is_valid() and formset.is_valid()):
            return self._render_form(form, formset)

        speaker_scores = [
            {
                "team_member": row["team_member"],
                "score": row["score"],
                "notes": row.get("notes", ""),
                "eligible": row.get("eligible", True),
            }
            for row in formset.cleaned_data
            if row and row.get("score") is not None
        ]

        try:
            services.submit_oral_evaluation(
                self.oral_round,
                self.profile,
                self.team,
                form.scores(),
                form.cleaned_data.get("comments", ""),
                actor=request.user,
                speaker_scores=speaker_scores,
                request=request,
            )
        except ValidationError as exc:
            for message in exc.messages:
                messages.error(request, message)
            return self._render_form(form, formset)

        messages.success(request, _("Oral evaluation submitted."))
        return redirect("oral_rounds:judge-rounds")

    def _render_form(self, form: OralEvaluationForm, formset: SpeakerScoreFormSet) -> HttpResponse:
        return render(
            self.request,
            self.template_name,
            {
                "oral_round": self.oral_round,
                "team": self.team,
                "form": form,
                "formset": formset,
                "speaker_pairs": list(zip(self.members, formset, strict=False)),
                "criteria_max": ORAL_CRITERIA_MAX,
            },
        )

    def _render_readonly(self) -> HttpResponse:
        speakers = {
            speaker.team_member_id: speaker
            for speaker in self.evaluation.speakers.select_related("team_member")
        }
        speaker_rows = [
            {"member": member, "speaker": speakers.get(member.pk)} for member in self.members
        ]
        return render(
            self.request,
            self.template_name,
            {
                "oral_round": self.oral_round,
                "team": self.team,
                "evaluation": self.evaluation,
                "speaker_rows": speaker_rows,
                "criteria_max": ORAL_CRITERIA_MAX,
            },
        )


# -- Team schedule (TZ §15.2 "Oral Schedule") ------------------------------------


class TeamScheduleView(RepresentativeRequiredMixin, TemplateView):
    """`/team/schedule/` — the caller's own team's oral rounds."""

    template_name = "oral_rounds/team_schedule.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season = get_current_season()
        team = get_team_for(self.request.user, season) if season else None
        rows = []
        if team is not None:
            for oral_round in selectors.team_rounds(team):
                opponent = (
                    oral_round.respondent_team
                    if oral_round.claimant_team_id == team.pk
                    else oral_round.claimant_team
                )
                # Kod barqaror ("won"/"lost"), yorliq tarjima qilinadi. Shablon
                # faqat KOD bo'yicha solishtiradi: tarjima qilingan matn bilan
                # solishtirilsa uz/ru tilida nishon umuman chiqmasdi.
                result_code = None
                result = None
                if oral_round.status == RoundStatus.FINALIZED:
                    won = oral_round.winner_team_id == team.pk
                    result_code = "won" if won else "lost"
                    result = _("Won") if won else _("Lost")
                rows.append(
                    {
                        "round": oral_round,
                        "opponent_code": opponent.anonymous_code,
                        "result_code": result_code,
                        "result": result,
                    }
                )
        context["team"] = team
        context["rows"] = rows
        return context

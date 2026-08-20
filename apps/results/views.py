"""HTTP views for public results and the team-facing results cabinet
(TZ FR-RES-006,007, §15.1, §15.2).

SECURITY (§10.15): `PublicResultsView` is anonymous and public, and renders
ONLY published rows/awards — via `apps.results.selectors.published_results`
and `.published_awards`, which filter strictly on status in the query itself
(see the module docstring there). `TeamResultsView` shows the caller's own
result row once it reaches `APPROVED`/`PUBLISHED`, but never another team's
row, and never reveals `rank` before the row is actually `PUBLISHED`
(FR-RES-006) — real team/institution names ARE shown here and on the public
page by design, since publication is what reveals identity (unlike the
anonymous judge-facing pages elsewhere in the project).
"""

from typing import Any

from django.db.models import Q
from django.views.generic import TemplateView

from apps.certificates.models import Certificate
from apps.competitions.selectors import get_current_season
from apps.results import selectors
from apps.results.models import ResultStatus, TeamSeasonResult
from apps.teams.models import Team
from apps.teams.selectors import get_team_for
from apps.teams.views import RepresentativeRequiredMixin

DETAIL_STATUSES = (ResultStatus.APPROVED, ResultStatus.PUBLISHED)


class PublicResultsView(TemplateView):
    """`/results/` — public, no login required (FR-RES-006, FR-RES-007)."""

    template_name = "results/public.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season = get_current_season()
        context["season"] = season
        context["results"] = selectors.published_results(season) if season else []
        context["awards"] = selectors.published_awards(season) if season else []
        return context


def _certificates_for(team: Team) -> list[Certificate]:
    """Certificates issued to this team's people or code, excluding revoked ones.

    Recipients are matched by `Certificate.recipient_reference`, which
    `apps.certificates.tasks.bulk_generate_certificates` fills with the
    `TeamMember`/`Coach` primary key. That reference — not a name and no longer
    an e-mail address — is the only stable link between a person and a
    certificate, so it must stay in sync with the issuing side: if a new issuing
    path forgets it, a representative silently stops seeing their certificates.
    """
    references = {str(member.pk) for member in team.members.filter(is_active=True)}
    coach = getattr(team, "coach", None)
    if coach is not None:
        references.add(str(coach.pk))
    query = Q(recipient_reference__in=references) if references else Q(pk__in=[])
    if team.anonymous_code:
        query |= Q(team_or_institution=team.anonymous_code)
    return list(
        Certificate.objects.filter(season=team.season)
        .filter(query, revoked_at__isnull=True)
        .order_by("-issued_at")
    )


class TeamResultsView(RepresentativeRequiredMixin, TemplateView):
    """`/team/results/` — the caller's own result row + certificates (§15.2)."""

    template_name = "results/team.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        season = get_current_season()
        team = get_team_for(self.request.user, season) if season else None
        result = None
        show_details = False
        pending_publication = False
        certificates: list[Certificate] = []
        if team is not None:
            result = TeamSeasonResult.objects.filter(season=season, team=team).first()
            if result is not None and result.status in DETAIL_STATUSES:
                show_details = True
                pending_publication = result.status == ResultStatus.APPROVED
            certificates = _certificates_for(team)
        context["team"] = team
        context["result"] = result
        context["show_details"] = show_details
        context["pending_publication"] = pending_publication
        context["certificates"] = certificates
        return context

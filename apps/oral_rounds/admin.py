"""Django-admin registrations for oral rounds (TZ FR-RND-001..006, FR-TIM,
FR-OEV-001..004).

`RoundStage`/`Venue` are plain metadata — the same direct model-form CRUD the
management UI uses — and stay fully editable here. Every other model's
process-owned fields (pairing, judge assignment, timer lifecycle, evaluation
submission, finalization) must only ever change through
`apps.oral_rounds.services`; adding rows through the admin is disabled for
those, same emergency-fallback-only pattern as apps/written_evaluations/admin.py
and apps/judges/admin.py.
"""

from django.contrib import admin

from apps.oral_rounds.models import (
    OralEvaluation,
    OralRound,
    RoundJudge,
    RoundStage,
    SpeakerEvaluation,
    TimerSession,
    Venue,
)


@admin.register(RoundStage)
class RoundStageAdmin(admin.ModelAdmin):
    list_display = ["season", "name", "order", "type", "pairing_method", "judge_count"]
    list_filter = ["season", "type", "pairing_method"]
    search_fields = ["name"]


@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ["season", "name", "room", "type"]
    list_filter = ["season", "type"]
    search_fields = ["name", "room"]


@admin.register(OralRound)
class OralRoundAdmin(admin.ModelAdmin):
    list_display = [
        "stage",
        "round_number",
        "claimant_team",
        "respondent_team",
        "status",
        "winner_team",
        "starts_at",
    ]
    list_filter = ["status", "stage__season"]
    search_fields = ["claimant_team__anonymous_code", "respondent_team__anonymous_code"]
    readonly_fields = [
        "status",
        "winner_team",
        "finalized_at",
        "operator_token_hash",
        "operator_token_expires_at",
    ]

    def has_add_permission(self, request) -> bool:
        return False


@admin.register(RoundJudge)
class RoundJudgeAdmin(admin.ModelAdmin):
    list_display = ["oral_round", "judge", "is_presiding"]
    search_fields = ["judge__user__phone"]
    readonly_fields = ["oral_round", "judge"]

    def has_add_permission(self, request) -> bool:
        return False


@admin.register(TimerSession)
class TimerSessionAdmin(admin.ModelAdmin):
    list_display = [
        "oral_round",
        "segment",
        "status",
        "allocated_seconds",
        "started_at",
        "finished_at",
    ]
    list_filter = ["segment", "status"]
    readonly_fields = [
        "oral_round",
        "segment",
        "started_at",
        "finished_at",
        "paused_seconds",
        "last_paused_at",
        "audit_data",
    ]

    def has_add_permission(self, request) -> bool:
        return False


@admin.register(OralEvaluation)
class OralEvaluationAdmin(admin.ModelAdmin):
    list_display = ["oral_round", "judge", "team", "total_score", "submitted_at"]
    list_filter = ["submitted_at"]
    search_fields = ["team__anonymous_code", "judge__user__phone"]
    readonly_fields = [
        "oral_round",
        "judge",
        "team",
        "legal_knowledge_score",
        "answers_score",
        "advocacy_score",
        "rebuttal_score",
        "etiquette_score",
        "total_score",
        "comments",
        "submitted_at",
    ]

    def has_add_permission(self, request) -> bool:
        return False


@admin.register(SpeakerEvaluation)
class SpeakerEvaluationAdmin(admin.ModelAdmin):
    list_display = ["oral_evaluation", "team_member", "score", "eligible_for_best_speaker"]
    search_fields = ["team_member__last_name", "team_member__first_name"]
    readonly_fields = [
        "oral_evaluation",
        "team_member",
        "score",
        "notes",
        "eligible_for_best_speaker",
    ]

    def has_add_permission(self, request) -> bool:
        return False

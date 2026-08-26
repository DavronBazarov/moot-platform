"""Read-mostly django-admin registrations for written evaluations
(TZ FR-ASG-001..003, FR-WEV-001..006).

Assignment and evaluation lifecycle fields must only ever change through
`apps.written_evaluations.services` (workload/conflict checks, audit trail,
lock-on-submit, reopen-with-reason) — never through a raw admin edit. Every
field is read-only here and adding new rows is disabled: records only ever
come from `assign_judges` / `reassign` / `save_evaluation`, same emergency-
fallback-only pattern as `apps.memorandums.admin` / `apps.judges.admin`.
"""

from django.contrib import admin

from apps.written_evaluations.models import WrittenAssignment, WrittenEvaluation


@admin.register(WrittenAssignment)
class WrittenAssignmentAdmin(admin.ModelAdmin):
    list_display = ["memorandum", "judge", "status", "deadline", "assigned_by", "created_at"]
    list_filter = ["status"]
    search_fields = [
        "memorandum__team__name",
        "memorandum__team__anonymous_code",
        "judge__user__email",
    ]
    readonly_fields = [
        "memorandum",
        "judge",
        "status",
        "deadline",
        "assigned_by",
        "reassigned_from",
    ]

    def has_add_permission(self, request) -> bool:
        return False


@admin.register(WrittenEvaluation)
class WrittenEvaluationAdmin(admin.ModelAdmin):
    list_display = ["assignment", "total_score", "submitted_at", "reopened_at"]
    list_filter = ["anonymity_violation_flag"]
    search_fields = [
        "assignment__memorandum__team__name",
        "assignment__memorandum__team__anonymous_code",
        "assignment__judge__user__email",
    ]
    readonly_fields = [
        "assignment",
        "legal_analysis_score",
        "facts_score",
        "sources_score",
        "structure_score",
        "formatting_score",
        "total_score",
        "comments",
        "anonymity_violation_flag",
        "draft_saved_at",
        "submitted_at",
        "reopened_at",
        "reopened_by",
        "reopen_reason",
    ]

    def has_add_permission(self, request) -> bool:
        return False

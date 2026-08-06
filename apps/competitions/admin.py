from django.contrib import admin

from apps.competitions.models import Season, SeasonDeadline, SeasonScoringConfig


class SeasonDeadlineInline(admin.TabularInline):
    model = SeasonDeadline
    extra = 0


class SeasonScoringConfigInline(admin.StackedInline):
    model = SeasonScoringConfig
    extra = 0
    max_num = 1


@admin.register(Season)
class SeasonAdmin(admin.ModelAdmin):
    list_display = ["year", "name", "status", "is_current"]
    list_filter = ["status", "is_current"]
    search_fields = ["name", "slug"]
    ordering = ["-year"]
    prepopulated_fields = {"slug": ("name",)}
    inlines = [SeasonDeadlineInline, SeasonScoringConfigInline]


@admin.register(SeasonDeadline)
class SeasonDeadlineAdmin(admin.ModelAdmin):
    list_display = ["season", "type", "ends_at", "is_hard_deadline"]
    list_filter = ["type", "is_hard_deadline"]
    search_fields = ["season__name"]


@admin.register(SeasonScoringConfig)
class SeasonScoringConfigAdmin(admin.ModelAdmin):
    list_display = ["season", "written_weight", "oral_weight", "decimal_step"]
    search_fields = ["season__name"]

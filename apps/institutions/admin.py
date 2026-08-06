from django.contrib import admin

from apps.institutions.models import Institution


@admin.register(Institution)
class InstitutionAdmin(admin.ModelAdmin):
    list_display = ["name", "country", "city", "created_at"]
    list_filter = ["country"]
    search_fields = ["name", "normalized_name", "city", "country"]
    readonly_fields = ["normalized_name"]

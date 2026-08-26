from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from apps.accounts.models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ["email"]
    list_display = ["email", "first_name", "last_name", "role", "is_active", "is_staff"]
    list_filter = ["role", "is_active", "is_staff"]
    search_fields = ["email", "first_name", "last_name"]
    # `email_verified_at` va `google_sub` faqat o'qish uchun: birinchisini
    # qo'lda yozish tasdiqlash oqimini chetlab o'tardi (buning uchun
    # `/management/users/<pk>/verify-email/` bor, u sababni auditga yozadi),
    # ikkinchisi esa Google bergan barqaror identifikator — uni tahrirlash
    # boshqa odamning hisobini bog'lab qo'yish demakdir.
    readonly_fields = ["email_verified_at", "google_sub", "last_login"]
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal info", {"fields": ("first_name", "last_name", "role", "language")}),
        (
            "Permissions",
            {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Dates", {"fields": ("last_login", "email_verified_at")}),
        ("Google", {"fields": ("google_sub",)}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "role", "password1", "password2")}),
    )

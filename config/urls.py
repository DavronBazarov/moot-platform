from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path

from apps.content.views import HomeView


def healthz(request):
    return JsonResponse({"status": "ok"})


# Tildan mustaqil manzillar (prefikssiz)
urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("healthz/", healthz, name="healthz"),
    # Google `redirect_uri` ni belgima-belgi solishtiradi, shuning uchun bu
    # manzil BITTA va o'zgarmas bo'lishi kerak — til prefiksi bo'lmaydi.
    # Alohida namespace: `apps.accounts.urls` allaqachon `accounts` nomini
    # egallagan va bitta `app_name` ni ikki marta ulab bo'lmaydi.
    path("accounts/google/", include("apps.accounts.oauth_urls")),
]

# Qolgan hammasi til prefiksi bilan: asosiy til (uz) prefikssiz — "/",
# boshqalari "/ru/...", "/en/..."
urlpatterns += i18n_patterns(
    # `set_language` ATAYLAB shu yerda: u `translate_url` bilan joriy manzilni
    # yangi tilga o'giradi, buning uchun esa manzilni tanib olishi kerak.
    # Prefikssiz `/i18n/setlang/` ga POST kelganda faol til har doim asosiy til
    # bo'lib qoladi va `/ru/case/` kabi manzil tanilmay, foydalanuvchi eski
    # tildagi sahifada qolib ketardi.
    path("i18n/", include("django.conf.urls.i18n")),
    path("", HomeView.as_view(), name="home"),
    path("accounts/", include("apps.accounts.urls")),
    path("", include("apps.competitions.urls")),
    path("", include("apps.content.urls")),
    path("", include("apps.common.urls")),
    path("", include("apps.content.management_urls")),
    path("", include("apps.teams.urls")),
    path("", include("apps.judges.urls")),
    path("", include("apps.cases.urls")),
    path("", include("apps.certificates.urls")),
    path("", include("apps.appeals.urls")),
    path("", include("apps.results.urls")),
    path("", include("apps.memorandums.urls")),
    path("", include("apps.written_evaluations.urls")),
    path("", include("apps.oral_rounds.urls")),
    path("", include("apps.teams.file_urls")),
    path("", include("apps.judges.file_urls")),
    path("", include("apps.memorandums.file_urls")),
    path("", include("apps.written_evaluations.file_urls")),
    path("", include("apps.teams.management_urls")),
    path("", include("apps.institutions.management_urls")),
    path("", include("apps.judges.management_urls")),
    path("", include("apps.cases.management_urls")),
    path("", include("apps.memorandums.management_urls")),
    path("", include("apps.written_evaluations.management_urls")),
    path("", include("apps.oral_rounds.management_urls")),
    path("", include("apps.appeals.management_urls")),
    path("", include("apps.results.management_urls")),
    path("", include("apps.certificates.management_urls")),
    path("", include("apps.notifications.urls")),
    path("", include("apps.notifications.management_urls")),
    path("", include("apps.accounts.management_urls")),
    path("", include("apps.audit.management_urls")),
    path("", include("apps.common.report_urls")),
    prefix_default_language=False,
)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

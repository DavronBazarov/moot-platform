"""Google orqali kirish manzillari — ALOHIDA namespace.

`app_name` ATAYLAB `accounts` emas: bitta `app_name` ni ikki marta ulash
mumkin emas — `URLResolver._populate` `reversed(url_patterns)` bo'ylab yuradi
va namespace lug'atiga yozadi, ya'ni ro'yxatdagi BIRINCHI `include` butun
namespace'ni egallab oladi. Natijada `accounts:login` jimgina yo'qolardi va
buni hech qanday xato ko'rsatmasdi.
"""

from django.urls import path

from apps.accounts import oauth_views

app_name = "google_oauth"

urlpatterns = [
    path("start/", oauth_views.GoogleLoginStartView.as_view(), name="start"),
    path("callback/", oauth_views.GoogleCallbackView.as_view(), name="callback"),
]

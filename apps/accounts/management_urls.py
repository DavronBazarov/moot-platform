"""Boshqaruv panelidagi foydalanuvchilar bo'limining marshrutlari.

YANGI FAYL. `apps/accounts/urls.py` (ochiq kirish oqimi) alohida qoladi va
`accounts/` prefiksi bilan ulanadi; bu modul esa boshqa boshqaruv
bo'limlari kabi `/management/...` ostida, `config/urls.py` da prefikssiz
`include` qilinadi.
"""

from django.urls import path

from apps.accounts.management_views import (
    UserActiveToggleView,
    UserDetailView,
    UserListView,
    UserPasswordResetView,
    UserVerifyEmailView,
)

app_name = "accounts_mgmt"

urlpatterns = [
    path("management/users/", UserListView.as_view(), name="list"),
    path("management/users/<uuid:pk>/", UserDetailView.as_view(), name="detail"),
    path(
        "management/users/<uuid:pk>/reset-password/",
        UserPasswordResetView.as_view(),
        name="reset-password",
    ),
    path(
        "management/users/<uuid:pk>/toggle-active/",
        UserActiveToggleView.as_view(),
        name="toggle-active",
    ),
    path(
        "management/users/<uuid:pk>/verify-email/",
        UserVerifyEmailView.as_view(),
        name="verify-email",
    ),
]

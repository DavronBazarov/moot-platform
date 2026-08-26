"""Public account routes (TZ FR-AUTH-001, 002, 003).

Mounted under `accounts/` INSIDE `i18n_patterns` (`config/urls.py`), which is
what lets a mailed link carry the recipient's own language prefix.
"""

from django.urls import path

from apps.accounts import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.LoginView.as_view(), name="login"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    # -- Email confirmation ---------------------------------------------------
    # The three literal `verify/…` routes MUST stay above the token route:
    # `<str:uidb64>` matches "resend" and "change" perfectly well, and a
    # converter that swallows them turns both buttons into an invalid-link
    # page with nothing on screen to explain it.
    path("verify/", views.EmailVerifyStatusView.as_view(), name="verify-email-status"),
    path("verify/resend/", views.EmailVerifyResendView.as_view(), name="verify-email-resend"),
    path("verify/change/", views.EmailChangeView.as_view(), name="email-change"),
    path("verify/<uidb64>/<token>/", views.EmailVerifyView.as_view(), name="verify-email"),
    # -- Passwords ------------------------------------------------------------
    path("password/", views.PasswordChangeView.as_view(), name="password-change"),
    path(
        "password/done/",
        views.PasswordChangeDoneView.as_view(),
        name="password-change-done",
    ),
    path("password/reset/", views.PasswordResetView.as_view(), name="password-reset"),
    path(
        "password/reset/done/",
        views.PasswordResetDoneView.as_view(),
        name="password-reset-done",
    ),
    path(
        "password/reset/<uidb64>/<token>/",
        views.PasswordResetConfirmView.as_view(),
        name="password-reset-confirm",
    ),
    path(
        "password/reset/complete/",
        views.PasswordResetCompleteView.as_view(),
        name="password-reset-complete",
    ),
]

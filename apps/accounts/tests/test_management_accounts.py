"""Boshqaruv panelidagi foydalanuvchilar bo'limi (TZ FR-AUTH-003, FR-AUTH-005).

Bu ekran pochta qutisi o'lgan yoki xato yozilgan holatda parolni tiklashning
YAGONA yo'li bo'lib qoladi, shuning uchun uning ruxsat chegaralari (imtiyoz
oshirish), audit izi va parolning hech qayerga sizib chiqmasligi shu yerda
qo'riqlanadi.
"""

import pytest
from django.test import Client
from django.urls import reverse

from apps.accounts.models import Roles, User
from apps.audit.models import AuditLog
from apps.notifications.models import Notification

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"
NEW_PASSWORD = "Tashkent-Moot-2026"

# Manzil bazada DOIM kichik harfda saqlanadi — buni `user_email_is_lowercase`
# CheckConstraint ham tekshiradi, shuning uchun testlarda ham aynan shu
# ko'rinish ishlatiladi. Indekslar `AUTO_INDEX_BASE` dan kichik: avtomatik
# hisoblagich bilan hech qachon to'qnashmaydi.
EMAILS = {
    Roles.TEAM: "rep0000001@example.test",
    Roles.JUDGE: "judge0000001@example.test",
    Roles.ADMIN: "admin0000001@example.test",
    Roles.SUPERADMIN: "admin0000002@example.test",
}


def make_user(role: str, email: str | None = None, **extra) -> User:
    return User.objects.create_user(
        email=email or EMAILS[role], password=PASSWORD, role=role, **extra
    )


def reset_url(user: User) -> str:
    return reverse("accounts_mgmt:reset-password", args=[user.pk])


def toggle_url(user: User) -> str:
    return reverse("accounts_mgmt:toggle-active", args=[user.pk])


# -- Ro'yxat va detal: ruxsat ------------------------------------------------


def test_user_list_redirects_anonymous(client):
    response = client.get(reverse("accounts_mgmt:list"))

    assert response.status_code == 302
    assert response.url.startswith(reverse("accounts:login"))


@pytest.mark.parametrize("role", [Roles.TEAM, Roles.JUDGE])
def test_user_list_forbidden_for_non_management_roles(client, role):
    client.force_login(make_user(role))

    assert client.get(reverse("accounts_mgmt:list")).status_code == 403


def test_user_list_shows_users_to_admin(client):
    admin = make_user(Roles.ADMIN)
    target = make_user(Roles.TEAM, first_name="Aziza", last_name="Karimova")
    client.force_login(admin)

    response = client.get(reverse("accounts_mgmt:list"))

    assert response.status_code == 200
    assert target in response.context["users"]
    assert target.email in response.content.decode()


def test_user_list_filters_by_role(client):
    admin = make_user(Roles.ADMIN)
    team_user = make_user(Roles.TEAM)
    client.force_login(admin)

    response = client.get(reverse("accounts_mgmt:list"), {"role": Roles.JUDGE})

    assert response.status_code == 200
    assert list(response.context["users"]) == []
    assert team_user.email not in response.content.decode()


def test_user_list_searches_by_email(client):
    admin = make_user(Roles.ADMIN)
    target = make_user(Roles.TEAM)
    client.force_login(admin)

    response = client.get(reverse("accounts_mgmt:list"), {"q": "rep0000001"})

    # Admin o'z manzilini sarlavhada baribir ko'radi — jadval mazmuni
    # (`users`) bo'yicha tekshiriladi, HTML matni bo'yicha emas.
    assert list(response.context["users"]) == [target]


def test_detail_shows_reset_and_block_forms(client):
    admin = make_user(Roles.ADMIN)
    target = make_user(Roles.TEAM)
    client.force_login(admin)

    response = client.get(reverse("accounts_mgmt:detail", args=[target.pk]))

    content = response.content.decode()
    assert response.status_code == 200
    assert response.context["can_manage"] is True
    assert reset_url(target) in content
    assert toggle_url(target) in content


def test_detail_hides_reset_form_when_not_allowed(client):
    admin = make_user(Roles.ADMIN)
    client.force_login(admin)

    response = client.get(reverse("accounts_mgmt:detail", args=[admin.pk]))

    assert response.status_code == 200
    assert reset_url(admin) not in response.content.decode()


# -- Parol tiklash -----------------------------------------------------------


def test_admin_can_reset_team_user_password(client):
    admin = make_user(Roles.ADMIN)
    target = make_user(Roles.TEAM)
    client.force_login(admin)

    response = client.post(reset_url(target), {"new_password": "", "reason": "Called the office"})

    assert response.status_code == 200
    target.refresh_from_db()
    assert not target.check_password(PASSWORD)
    # Generatsiya qilingan parol javob tanasida BIR MARTA ko'rsatiladi.
    generated = response.context["new_password"]
    assert generated in response.content.decode()
    assert target.check_password(generated)


def test_manual_password_is_applied(client):
    admin = make_user(Roles.ADMIN)
    target = make_user(Roles.TEAM)
    client.force_login(admin)

    response = client.post(
        reset_url(target), {"new_password": NEW_PASSWORD, "reason": "Lost the password"}
    )

    assert response.status_code == 200
    target.refresh_from_db()
    assert target.check_password(NEW_PASSWORD)


def test_reset_writes_audit_log_without_the_password(client):
    admin = make_user(Roles.ADMIN)
    target = make_user(Roles.TEAM)
    client.force_login(admin)

    client.post(reset_url(target), {"new_password": NEW_PASSWORD, "reason": "Lost the password"})

    entry = AuditLog.objects.get(action="user.password_reset")
    assert entry.actor == admin
    assert entry.object_id == str(target.pk)
    assert entry.reason == "Lost the password"
    assert NEW_PASSWORD not in str(entry.after_data)
    assert NEW_PASSWORD not in str(entry.before_data)


def test_reset_creates_notification_for_target(client):
    admin = make_user(Roles.ADMIN)
    target = make_user(Roles.TEAM)
    client.force_login(admin)

    client.post(reset_url(target), {"new_password": "", "reason": "Called the office"})

    assert Notification.objects.filter(user=target, type="account").exists()


def test_reset_invalidates_target_sessions(client):
    admin = make_user(Roles.ADMIN)
    target = make_user(Roles.TEAM)
    target_client = Client()
    target_client.force_login(target)
    assert "_auth_user_id" in target_client.session

    client.force_login(admin)
    client.post(reset_url(target), {"new_password": NEW_PASSWORD, "reason": "Compromised"})

    response = target_client.get(reverse("accounts_mgmt:list"))
    assert response.status_code == 302  # sessiya bekor bo'ldi — kirishga qaytadi


def test_admin_cannot_reset_superadmin_password(client):
    admin = make_user(Roles.ADMIN)
    target = make_user(Roles.SUPERADMIN)
    client.force_login(admin)

    response = client.post(reset_url(target), {"new_password": "", "reason": "No"})

    assert response.status_code == 403
    target.refresh_from_db()
    assert target.check_password(PASSWORD)


def test_superadmin_can_reset_admin_password(client):
    superadmin = make_user(Roles.SUPERADMIN)
    target = make_user(Roles.ADMIN)
    client.force_login(superadmin)

    response = client.post(reset_url(target), {"new_password": "", "reason": "Rotation"})

    assert response.status_code == 200


def test_admin_cannot_reset_own_password(client):
    admin = make_user(Roles.ADMIN)
    client.force_login(admin)

    response = client.post(reset_url(admin), {"new_password": "", "reason": "Mine"})

    assert response.status_code == 403


def test_weak_manual_password_is_rejected(client):
    admin = make_user(Roles.ADMIN)
    target = make_user(Roles.TEAM)
    client.force_login(admin)

    response = client.post(reset_url(target), {"new_password": "1234", "reason": "Weak"})

    assert response.status_code == 400
    target.refresh_from_db()
    assert target.check_password(PASSWORD)
    assert not AuditLog.objects.filter(action="user.password_reset").exists()


def test_reason_is_required(client):
    admin = make_user(Roles.ADMIN)
    target = make_user(Roles.TEAM)
    client.force_login(admin)

    response = client.post(reset_url(target), {"new_password": NEW_PASSWORD, "reason": ""})

    assert response.status_code == 400
    target.refresh_from_db()
    assert target.check_password(PASSWORD)


# -- Bloklash (FR-AUTH-005) --------------------------------------------------


def test_admin_blocks_and_unblocks_account(client):
    admin = make_user(Roles.ADMIN)
    target = make_user(Roles.TEAM)
    client.force_login(admin)

    client.post(toggle_url(target), {"reason": "Suspicious activity"})
    target.refresh_from_db()
    assert target.is_active is False
    assert AuditLog.objects.filter(action="user.blocked", object_id=str(target.pk)).exists()
    assert Notification.objects.filter(user=target, type="account").count() == 1

    client.post(toggle_url(target), {"reason": "Cleared"})
    target.refresh_from_db()
    assert target.is_active is True
    assert AuditLog.objects.filter(action="user.unblocked", object_id=str(target.pk)).exists()


def test_admin_cannot_block_superadmin(client):
    admin = make_user(Roles.ADMIN)
    target = make_user(Roles.SUPERADMIN)
    client.force_login(admin)

    response = client.post(toggle_url(target), {"reason": "No"})

    assert response.status_code == 403
    target.refresh_from_db()
    assert target.is_active is True


def test_team_role_cannot_block_anyone(client):
    actor = make_user(Roles.TEAM)
    target = make_user(Roles.JUDGE)
    client.force_login(actor)

    assert client.post(toggle_url(target), {"reason": "No"}).status_code == 403

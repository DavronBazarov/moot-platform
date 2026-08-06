import pytest

from apps.accounts.models import Roles, User

pytestmark = pytest.mark.django_db


def test_create_user_with_email():
    user = User.objects.create_user(email="rep@example.com", password="x", role=Roles.TEAM)
    assert user.email == "rep@example.com"
    assert user.role == Roles.TEAM
    assert not user.is_staff
    assert user.check_password("x")
    assert user.pk is not None


def test_create_superuser_defaults():
    admin = User.objects.create_superuser(email="root@example.com", password="x")
    assert admin.is_staff
    assert admin.is_superuser
    assert admin.role == Roles.SUPERADMIN


def test_email_is_username_field():
    assert User.USERNAME_FIELD == "email"


def test_email_verification_flag():
    user = User.objects.create_user(email="v@example.com", password="x", role=Roles.JUDGE)
    assert not user.email_verified
    user.mark_email_verified()
    user.refresh_from_db()
    assert user.email_verified

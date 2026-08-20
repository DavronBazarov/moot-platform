"""`User` modeli — identifikator TELEFON raqami (email emas).

Bu yerdagi testlar "kim tizimga kira oladi" invariantini qo'riqlaydi:
menejer normallashtiradi, baza bitta ko'rinishni saqlaydi, ekranda esa
o'qiladigan nom chiqadi.
"""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.utils import InternalError

from apps.accounts.models import Roles, User

pytestmark = pytest.mark.django_db


def test_create_user_with_phone():
    user = User.objects.create_user(phone="+998901234567", password="x", role=Roles.TEAM)
    assert user.phone == "+998901234567"
    assert user.role == Roles.TEAM
    assert not user.is_staff
    assert user.check_password("x")
    assert user.pk is not None


def test_create_user_normalizes_the_typed_form():
    """Foydalanuvchi qanday yozsa ham bazada bitta ko'rinish turadi —
    aks holda kirish jimgina uzilib qolardi."""
    user = User.objects.create_user(phone="90 123 45 67", password="x", role=Roles.TEAM)
    assert user.phone == "+998901234567"


def test_create_user_rejects_a_foreign_number():
    with pytest.raises(ValidationError):
        User.objects.create_user(phone="+7 701 123 45 67", password="x", role=Roles.TEAM)


def test_create_user_requires_a_phone():
    with pytest.raises(ValueError, match="Phone is required"):
        User.objects.create_user(phone="", password="x", role=Roles.TEAM)


def test_create_superuser_defaults():
    admin = User.objects.create_superuser(phone="+998901110000", password="x")
    assert admin.is_staff
    assert admin.is_superuser
    assert admin.role == Roles.SUPERADMIN


def test_phone_is_username_field():
    assert User.USERNAME_FIELD == "phone"
    assert User.REQUIRED_FIELDS == []


def test_phone_is_unique_across_written_forms():
    """Ikki xil yozuv bitta qiymatga kelgani uchun ikkinchi hisob ochilmaydi."""
    User.objects.create_user(phone="+998901234567", password="x", role=Roles.TEAM)
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user(phone="901234567", password="x", role=Roles.JUDGE)


def test_database_rejects_an_unnormalized_phone():
    """ORM'ni chetlab o'tgan yozuv ham bitta ko'rinish qoidasini buza olmaydi
    (`user_phone_is_normalized_uz` CheckConstraint)."""
    user = User(phone="998901234567", role=Roles.TEAM)
    user.set_password("x")
    with pytest.raises((IntegrityError, InternalError)), transaction.atomic():
        user.save()


def test_model_validation_rejects_an_unnormalized_phone():
    user = User(phone="90 123 45 67", role=Roles.TEAM)
    with pytest.raises(ValidationError) as exc:
        user.full_clean(exclude=["password"])
    assert "phone" in exc.value.error_dict


def test_str_is_the_stored_phone():
    user = User.objects.create_user(phone="+998901234567", password="x", role=Roles.TEAM)
    assert str(user) == "+998901234567"


def test_display_name_prefers_the_full_name():
    user = User.objects.create_user(
        phone="+998901234567",
        password="x",
        role=Roles.TEAM,
        first_name="Aziz",
        last_name="Karimov",
    )
    assert user.get_full_name() == "Aziz Karimov"
    assert user.get_short_name() == "Aziz"
    assert user.display_name == "Aziz Karimov"


def test_display_name_falls_back_to_a_readable_phone():
    """Ismsiz hisob uchun ham sarlavha o'qiladigan bo'lib qoladi."""
    user = User.objects.create_user(phone="+998901234567", password="x", role=Roles.JUDGE)
    assert user.display_name == "+998 90 123 45 67"
    assert user.phone_display == "+998 90 123 45 67"
    assert user.get_short_name() == "+998901234567"


def test_default_ordering_is_by_phone():
    User.objects.create_user(phone="+998931234567", password="x", role=Roles.JUDGE)
    User.objects.create_user(phone="+998901234567", password="x", role=Roles.TEAM)
    assert list(User.objects.values_list("phone", flat=True)) == [
        "+998901234567",
        "+998931234567",
    ]


def test_user_has_no_email_field():
    """Email loyihadan butunlay olib tashlangan — qoldiq maydon bo'lmasin."""
    names = {field.name for field in User._meta.get_fields()}
    assert "email" not in names
    assert "email_verified_at" not in names


@pytest.mark.parametrize(
    ("role", "is_superuser", "management", "site_admin"),
    [
        (Roles.TEAM, False, False, False),
        (Roles.JUDGE, False, False, False),
        (Roles.ADMIN, False, True, False),
        (Roles.SUPERADMIN, False, True, True),
        (Roles.TEAM, True, True, True),
    ],
)
def test_role_helpers(role, is_superuser, management, site_admin):
    user = User(phone="+998901234567", role=role, is_superuser=is_superuser)
    assert user.is_management_staff is management
    assert user.is_site_admin is site_admin

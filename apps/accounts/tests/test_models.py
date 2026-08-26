"""`User` modeli — identifikator EMAIL MANZILI (telefon emas).

Bu yerdagi testlar "kim tizimga kira oladi" invariantini qo'riqlaydi:
menejer normallashtiradi, baza bitta ko'rinishni saqlaydi (kichik harf —
`user_email_is_lowercase` CheckConstraint), ekranda esa o'qiladigan nom
chiqadi.
"""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import Roles, User
from apps.common.tests.helpers import ADMIN_ROLE, JUDGE_ROLE, email

pytestmark = pytest.mark.django_db

# Indekslar `AUTO_INDEX_BASE` (5 000 000) dan kichik — avtomatik hisoblagich
# bilan hech qachon to'qnashmaydi.
EMAIL = email(1)
OTHER_EMAIL = email(2)
JUDGE_EMAIL = email(1, JUDGE_ROLE)
ADMIN_EMAIL = email(1, ADMIN_ROLE)


def test_create_user_with_email():
    user = User.objects.create_user(email=EMAIL, password="x", role=Roles.TEAM)
    assert user.email == EMAIL
    assert user.role == Roles.TEAM
    assert not user.is_staff
    assert user.check_password("x")
    assert user.pk is not None


def test_create_user_lowercases_the_typed_form():
    """Odam xohlagan registrda yozadi, bazada esa bitta ko'rinish turadi —
    aks holda `ModelBackend` ayniq moslikni topolmay, kirish jimgina uzilardi."""
    user = User.objects.create_user(email="Alice@Example.COM", password="x", role=Roles.TEAM)
    assert user.email == "alice@example.com"


def test_create_user_requires_an_email():
    with pytest.raises(ValueError, match="Email is required"):
        User.objects.create_user(email="", password="x", role=Roles.TEAM)


def test_create_user_rejects_a_value_that_is_not_an_email():
    with pytest.raises(ValidationError):
        User.objects.create_user(email="not-an-email", password="x", role=Roles.TEAM)


def test_create_superuser_defaults():
    admin = User.objects.create_superuser(email=ADMIN_EMAIL, password="x")
    assert admin.is_staff
    assert admin.is_superuser
    assert admin.role == Roles.SUPERADMIN


def test_email_is_username_field():
    assert User.USERNAME_FIELD == "email"
    # `PasswordResetForm` va token generatori manzilni AYNAN `EMAIL_FIELD` dan
    # oladi — ikkisi ajralib ketsa parol tiklash jimgina ishlamay qolardi.
    assert User.EMAIL_FIELD == "email"
    assert User.REQUIRED_FIELDS == []


def test_email_is_unique_across_letter_case():
    """`Alice@…` va `alice@…` — bitta hisob, ikkinchisi ochilmaydi."""
    User.objects.create_user(email=EMAIL, password="x", role=Roles.TEAM)
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user(email=EMAIL.upper(), password="x", role=Roles.JUDGE)


def test_database_rejects_an_uppercased_email():
    """ORM'ni chetlab o'tgan yozuv ham kichik harf qoidasini buza olmaydi
    (`user_email_is_lowercase` CheckConstraint)."""
    user = User.objects.create_user(email=EMAIL, password="x", role=Roles.TEAM)
    # `.update()` menejerning normalizatsiyasini ham, `save()` ni ham chetlab
    # o'tadi — qolgani faqat bazaning o'z cheklovi.
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.filter(pk=user.pk).update(email="A@B.COM")


def test_model_validation_rejects_a_value_that_is_not_an_email():
    user = User(email="not-an-email", role=Roles.TEAM)
    with pytest.raises(ValidationError) as exc:
        user.full_clean(exclude=["password"])
    assert "email" in exc.value.error_dict


def test_str_is_the_stored_email():
    user = User.objects.create_user(email=EMAIL, password="x", role=Roles.TEAM)
    assert str(user) == EMAIL


def test_display_name_prefers_the_full_name():
    user = User.objects.create_user(
        email=EMAIL,
        password="x",
        role=Roles.TEAM,
        first_name="Aziz",
        last_name="Karimov",
    )
    assert user.get_full_name() == "Aziz Karimov"
    assert user.get_short_name() == "Aziz"
    assert user.display_name == "Aziz Karimov"


def test_display_name_falls_back_to_the_email():
    """Ismsiz hisob uchun ham sarlavha o'qiladigan bo'lib qoladi."""
    user = User.objects.create_user(email=JUDGE_EMAIL, password="x", role=Roles.JUDGE)
    assert user.display_name == JUDGE_EMAIL
    assert user.get_short_name() == JUDGE_EMAIL


def test_default_ordering_is_by_email():
    User.objects.create_user(email=EMAIL, password="x", role=Roles.TEAM)
    User.objects.create_user(email=JUDGE_EMAIL, password="x", role=Roles.JUDGE)
    assert list(User.objects.values_list("email", flat=True)) == [JUDGE_EMAIL, EMAIL]


# -- Tasdiqlash (FR-AUTH-002) ------------------------------------------------


def test_new_account_starts_unverified(make_user):
    """Yangi hisob tasdiqlanmagan bo'lib tug'iladi — tasdiqlash alohida qadam."""
    user = make_user(verified=False)
    assert user.email_verified_at is None
    assert user.is_email_verified is False


def test_is_email_verified_follows_the_timestamp(make_user):
    user = make_user(verified=False)
    assert not user.is_email_verified

    user.email_verified_at = timezone.now()
    user.save(update_fields=["email_verified_at"])
    user.refresh_from_db()

    assert user.is_email_verified


# -- Google identifikatori ---------------------------------------------------


def test_google_sub_is_unique_when_set():
    """Bitta Google hisobi ikkita platforma hisobiga bog'lana olmaydi."""
    User.objects.create_user(email=EMAIL, password="x", role=Roles.TEAM, google_sub="sub-1")
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user(
            email=OTHER_EMAIL, password="x", role=Roles.JUDGE, google_sub="sub-1"
        )


def test_two_accounts_may_both_have_an_empty_google_sub():
    """Noyoblik faqat TO'LDIRILGAN qiymatlarga — aks holda Google'siz ikkinchi
    hisob umuman ochilmasdi."""
    first = User.objects.create_user(email=EMAIL, password="x", role=Roles.TEAM)
    second = User.objects.create_user(email=OTHER_EMAIL, password="x", role=Roles.JUDGE)
    assert first.google_sub == ""
    assert second.google_sub == ""


def test_user_has_no_phone_field():
    """Telefon identifikator sifatida olib tashlangan — qoldiq maydon bo'lmasin."""
    names = {field.name for field in User._meta.get_fields()}
    assert "phone" not in names
    assert "phone_display" not in names
    assert not hasattr(User, "phone_display")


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
    user = User(email=EMAIL, role=role, is_superuser=is_superuser)
    assert user.is_management_staff is management
    assert user.is_site_admin is site_admin

"""Tests for the judge-facing cabinet UI (TZ FR-JUD-001..004, §15.3).

`apps.judges.urls` is not yet wired into `config/urls.py` (out of this app's
ownership — see the note at the top of `apps.judges.urls`; `apps.judges.file_urls`
is already wired there). To exercise the full request/response cycle regardless
of when that wiring lands, this module builds its own URLConf (`config.urls` +
`apps.judges.urls`) and activates it via pytest-django's `urls` marker, pointing
at this module itself.
"""

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone, translation

from apps.accounts.models import Roles, User
from apps.common.tests.helpers import JUDGE_ROLE, REP_ROLE, next_email
from apps.common.tests.helpers import email as email_for_index
from apps.competitions.models import SeasonStatus
from apps.competitions.services import create_season_with_defaults
from apps.institutions.models import Institution
from apps.judges.models import (
    ConflictDeclaration,
    DeclarationType,
    JudgeDocument,
    JudgeProfile,
    JudgeStatus,
)
from apps.judges.views import _build_checklist
from apps.notifications.models import Notification
from apps.teams.models import Team, TeamStatus

pytestmark = [
    pytest.mark.django_db,
]

PASSWORD = "correct-horse-battery"
JUDGE_EMAIL = email_for_index(1, JUDGE_ROLE)


# -- Fixtures -------------------------------------------------------------------


@pytest.fixture
def season():
    return create_season_with_defaults(
        name="Season 2026",
        year=2026,
        slug="season-2026",
        is_current=True,
        status=SeasonStatus.REGISTRATION_OPEN,
    )


@pytest.fixture
def judge_user() -> User:
    # Manzil TASDIQLANGAN: tasdiqlanmagan hisob ariza topshira olmaydi
    # (FR-AUTH-002, `apps.accounts.services.require_verified_email`).
    return User.objects.create_user(
        email=JUDGE_EMAIL,
        password=PASSWORD,
        role=Roles.JUDGE,
        email_verified_at=timezone.now(),
    )


@pytest.fixture
def judge(client, judge_user):
    """A logged-in judge with a `JudgeProfile` (as sign-up creates)."""
    JudgeProfile.objects.create(user=judge_user)
    client.force_login(judge_user)
    return judge_user


def add_document(profile: JudgeProfile) -> JudgeDocument:
    return JudgeDocument.objects.create(
        judge=profile,
        file=SimpleUploadedFile("cv.pdf", b"%PDF-1.4 test"),
    )


# -- Sign-up (FR-JUD-001) ---------------------------------------------------------


def test_signup_creates_judge_user_and_profile_and_logs_in_immediately(client):
    new_email = next_email(JUDGE_ROLE)
    response = client.post(
        reverse("judges:signup"),
        {
            "email": new_email,
            "first_name": "Ada",
            "last_name": "Lovelace",
            "password1": "a-very-strong-passw0rd",
            "password2": "a-very-strong-passw0rd",
        },
    )

    assert response.status_code == 302
    assert response.url == reverse("judges:dashboard")

    user = User.objects.get(email=new_email)
    assert user.role == Roles.JUDGE
    assert user.check_password("a-very-strong-passw0rd")
    assert JudgeProfile.objects.filter(user=user).exists()
    # No verification gate: the account is usable at once.
    assert client.session.get("_auth_user_id") == str(user.pk)


def test_signup_creates_a_welcome_notification_instead_of_an_email(client):
    new_email = next_email(JUDGE_ROLE)
    client.post(
        reverse("judges:signup"),
        {
            "email": new_email,
            "first_name": "Ada",
            "last_name": "Lovelace",
            "password1": "a-very-strong-passw0rd",
            "password2": "a-very-strong-passw0rd",
        },
    )

    user = User.objects.get(email=new_email)
    assert Notification.objects.filter(user=user, type="account").exists()


def test_signup_accepts_mixed_case_email_and_stores_normalized(client):
    response = client.post(
        reverse("judges:signup"),
        {
            "email": "  Ada.Lovelace@Example.TEST ",
            "first_name": "Ada",
            "last_name": "Lovelace",
            "password1": "a-very-strong-passw0rd",
            "password2": "a-very-strong-passw0rd",
        },
    )

    assert response.status_code == 302
    assert User.objects.filter(email="ada.lovelace@example.test").exists()


def test_signup_rejects_duplicate_email(client, judge_user):
    response = client.post(
        reverse("judges:signup"),
        {
            "email": f"  {JUDGE_EMAIL.upper()} ",  # same address as `judge_user`, written loosely
            "first_name": "Ada",
            "last_name": "Lovelace",
            "password1": "a-very-strong-passw0rd",
            "password2": "a-very-strong-passw0rd",
        },
    )

    assert response.status_code == 200
    assert response.context["form"].errors["email"]
    assert User.objects.filter(email=JUDGE_EMAIL).count() == 1


@pytest.fixture
def fresh_rate_limit():
    """`/register/` uchun soatiga 10 ta POST (`apps.common.middleware`), va
    hisoblagich butun test sessiyasi bo'ylab bitta — jamoa va hakam
    ro'yxatlari bir prefiksni bo'lishadi. Bu yerdagi testlar rate limitni emas,
    email maydonini sinaydi, shuning uchun hisoblagich oldindan tozalanadi.
    """
    cache.clear()
    yield


def test_signup_rejects_an_invalid_email(client, fresh_rate_limit):
    """Server manzil sintaksisini tekshiradi va noto'g'ri kiritilgan qiymatni
    jimgina qabul qilmaydi (`apps/common/email.py`)."""
    response = client.post(
        reverse("judges:signup"),
        {
            "email": "not-an-email",
            "first_name": "Ada",
            "last_name": "Lovelace",
            "password1": "a-very-strong-passw0rd",
            "password2": "a-very-strong-passw0rd",
        },
    )

    assert response.status_code == 200
    assert response.context["form"].errors["email"]
    assert not User.objects.filter(first_name="Ada").exists()


def test_signup_form_has_no_phone_field(client):
    response = client.get(reverse("judges:signup"))
    assert "phone" not in response.context["form"].fields


# -- Access control ---------------------------------------------------------


def test_dashboard_requires_login(client):
    response = client.get(reverse("judges:dashboard"))
    assert response.status_code == 302
    assert reverse("accounts:login") in response.url


def test_approved_judge_dashboard_links_to_its_work_pages(client, judge_user):
    """Yozma baholash va og'zaki raund sahifalariga kabinetdan havola bo'lishi kerak."""
    profile = JudgeProfile.objects.create(user=judge_user, status=JudgeStatus.APPROVED)
    assert profile.status == JudgeStatus.APPROVED
    client.force_login(judge_user)

    body = client.get(reverse("judges:dashboard")).content.decode()

    for url_name in ("written_evaluations:assignments", "oral_rounds:judge-rounds"):
        assert reverse(url_name) in body, url_name


def test_team_user_gets_403_on_judge_dashboard(client):
    team_user = User.objects.create_user(
        email=next_email(REP_ROLE), password=PASSWORD, role=Roles.TEAM
    )
    client.force_login(team_user)

    response = client.get(reverse("judges:dashboard"))
    assert response.status_code == 403


def test_logged_in_judge_reaches_the_dashboard_without_any_verification_step(client, judge_user):
    JudgeProfile.objects.create(user=judge_user)
    client.force_login(judge_user)

    response = client.get(reverse("judges:dashboard"))
    assert response.status_code == 200


# -- Documents ----------------------------------------------------------------


def test_document_upload_works(client, judge):
    profile = JudgeProfile.objects.get(user=judge)

    response = client.post(
        reverse("judges:documents"),
        {
            "document_type": "cv",
            "file": SimpleUploadedFile("cv.pdf", b"%PDF-1.4 test", content_type="application/pdf"),
        },
    )

    assert response.status_code == 302
    assert response.url == reverse("judges:documents")
    assert profile.documents.count() == 1
    document = profile.documents.get()
    assert document.document_type == "cv"


# -- Submit (FR-JUD-001) ---------------------------------------------------------


def test_submit_without_document_shows_error(client, season, judge):
    response = client.post(reverse("judges:submit"), follow=True)

    assert response.status_code == 200
    messages = [str(m) for m in response.context["messages"]]
    assert any("document" in message for message in messages)

    profile = JudgeProfile.objects.get(user=judge)
    assert profile.status == JudgeStatus.DRAFT


def test_submit_with_document_succeeds(client, season, judge):
    profile = JudgeProfile.objects.get(user=judge)
    add_document(profile)

    response = client.post(reverse("judges:submit"), follow=True)

    assert response.status_code == 200
    messages = [str(m) for m in response.context["messages"]]
    assert "Application submitted." in messages

    profile.refresh_from_db()
    assert profile.status == JudgeStatus.SUBMITTED
    assert profile.submitted_at is not None


# -- Conflict declarations (FR-JUD-004) ------------------------------------------


def test_conflict_declaration_create_and_confirm(client, season, judge):
    profile = JudgeProfile.objects.get(user=judge)
    institution = Institution.get_or_create_by_name("TSUL")

    response = client.post(
        reverse("judges:conflicts"),
        {
            "declaration_type": DeclarationType.INSTITUTION,
            "team": "",
            "institution": str(institution.pk),
            "has_conflict": "on",
            "details": "Former employer.",
        },
    )
    assert response.status_code == 302

    declaration = ConflictDeclaration.objects.get(judge=profile, institution=institution)
    assert declaration.has_conflict is True
    assert declaration.confirmed_at is None

    response = client.post(reverse("judges:conflict-confirm", args=[declaration.pk]), follow=True)
    assert response.status_code == 200
    messages = [str(m) for m in response.context["messages"]]
    assert "Declaration confirmed." in messages

    declaration.refresh_from_db()
    assert declaration.confirmed_at is not None


def test_conflict_team_choices_show_anonymous_code_not_team_name(client, season, judge):
    rep = User.objects.create_user(email=next_email(REP_ROLE), password=PASSWORD, role=Roles.TEAM)
    team = Team.objects.create(
        season=season,
        name="Very Secret Team Name",
        representative_user=rep,
        status=TeamStatus.APPROVED,
        anonymous_code="IDL-2026-A0001",
    )

    response = client.get(reverse("judges:conflicts"))

    assert response.status_code == 200
    content = response.content.decode()
    assert "IDL-2026-A0001" in content
    assert team.name not in content


# -- The country field starts filled in --------------------------------------
#
# The competition is run from Uzbekistan and nearly every judge types the same
# country, so the field opens with it already there. It is a suggestion, not a
# rule: a foreign judge overwrites it, and an existing value is never touched.


def test_a_new_profile_offers_the_host_country(client, judge):
    response = client.get(reverse("judges:profile"))

    assert response.context["form"]["country"].value() == "Uzbekistan"


def test_a_profile_that_already_names_a_country_keeps_it(client, judge_user):
    JudgeProfile.objects.create(user=judge_user, country="Kazakhstan")
    client.force_login(judge_user)

    response = client.get(reverse("judges:profile"))

    assert response.context["form"]["country"].value() == "Kazakhstan"


def test_the_default_is_only_a_suggestion(client, judge):
    """Someone who clears the field is not overruled."""
    client.post(
        reverse("judges:profile"),
        {
            "organization": "Someplace",
            "position": "",
            "country": "",
            "years_of_experience": "",
            "biography": "",
            "languages": "",
        },
    )

    assert JudgeProfile.objects.get(user__email=JUDGE_EMAIL).country == ""


# -- A declaration must name what it protects ---------------------------------
#
# `has_conflict_with_team()` matches on `team` or `institution`. A declaration
# carrying neither is invisible to the assignment algorithm, so the form used to
# accept a conflict that stopped nothing — and nobody was told.


@pytest.fixture
def approved_team(season):
    rep = User.objects.create_user(email=next_email(REP_ROLE), password=PASSWORD, role=Roles.TEAM)
    return Team.objects.create(
        season=season,
        name="Named Team",
        representative_user=rep,
        status=TeamStatus.APPROVED,
        anonymous_code="IDL-2026-B0002",
    )


def declaration_payload(**overrides) -> dict:
    payload = {
        "declaration_type": "institution",
        "team": "",
        "institution": "",
        "has_conflict": "on",
        "details": "I teach there.",
    }
    payload.update(overrides)
    return payload


def test_a_team_declaration_without_a_team_is_rejected(client, season, judge):
    response = client.post(
        reverse("judges:conflicts"), declaration_payload(declaration_type="team")
    )

    assert response.status_code == 200
    assert "team" in response.context["form"].errors
    assert not ConflictDeclaration.objects.exists()


def test_an_institution_declaration_without_an_institution_is_rejected(client, season, judge):
    response = client.post(reverse("judges:conflicts"), declaration_payload())

    assert response.status_code == 200
    assert "institution" in response.context["form"].errors
    assert not ConflictDeclaration.objects.exists()


def test_a_season_wide_declaration_cannot_carry_a_conflict(client, season, judge):
    """It names nobody, so it would block nobody — silently."""
    response = client.post(
        reverse("judges:conflicts"), declaration_payload(declaration_type="season")
    )

    assert response.status_code == 200
    assert "has_conflict" in response.context["form"].errors


def test_a_season_wide_declaration_of_no_conflict_is_accepted(client, season, judge):
    response = client.post(
        reverse("judges:conflicts"),
        declaration_payload(declaration_type="season", has_conflict=""),
    )

    assert response.status_code == 302
    assert ConflictDeclaration.objects.count() == 1


def test_a_declaration_that_names_a_team_is_accepted(client, season, judge, approved_team):
    response = client.post(
        reverse("judges:conflicts"),
        declaration_payload(declaration_type="team", team=str(approved_team.pk)),
    )

    assert response.status_code == 302
    assert ConflictDeclaration.objects.get().team == approved_team


def test_the_team_list_is_ordered_by_code_not_by_registration(client, season, judge):
    """Codes are random because order is information; the list must not give it back."""
    codes = ["IDL-2026-Z9999", "IDL-2026-A0001", "IDL-2026-M5000"]
    for index, code in enumerate(codes):
        rep = User.objects.create_user(
            email=next_email(REP_ROLE), password=PASSWORD, role=Roles.TEAM
        )
        Team.objects.create(
            season=season,
            name=f"Team {index}",
            representative_user=rep,
            status=TeamStatus.APPROVED,
            anonymous_code=code,
        )

    response = client.get(reverse("judges:conflicts"))

    listed = [str(team.anonymous_code) for team in response.context["form"].fields["team"].queryset]
    assert listed == sorted(codes)


# -- Ariza qadamlari ro'yxati ------------------------------------------------------


def test_the_checklist_names_tasks_and_never_claims_they_are_done(judge):
    """Band nomi VAZIFA bo'lishi kerak, bajarilgan ish emas.

    "Ariza topshirildi" deb yozilgan band, yonida "Kutilmoqda" nishoni turgan
    bo'lsa ham, topshirilgandek o'qiladi — jonli sinovda foydalanuvchi aynan
    shunga ishondi. Holat `done` da turadi, nomda emas, shuning uchun nom
    ikki holatda ham bir xil bo'lishi shart.
    """
    profile = JudgeProfile.objects.get(user=judge)

    with translation.override("en"):
        pending = [str(item["label"]) for item in _build_checklist(profile)]
        assert not any(item["done"] for item in _build_checklist(profile))

    assert pending == [
        "Fill in the profile",
        "Add at least one expertise area",
        "Upload at least one document",
        "Submit application",
    ]

    profile.organization = "Tashkent State University of Law"
    profile.country = "Uzbekistan"
    profile.years_of_experience = 7
    profile.status = JudgeStatus.SUBMITTED
    profile.save()
    add_document(profile)

    with translation.override("en"):
        assert [str(item["label"]) for item in _build_checklist(profile)] == pending

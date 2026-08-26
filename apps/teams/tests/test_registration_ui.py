"""Tests for the team-facing registration UI (TZ FR-TEAM-001..009, §15.2).

`apps.teams.urls` is not yet wired into `config/urls.py` (out of this app's
ownership — see the note at the top of `apps.teams.urls`). To exercise the full
request/response cycle regardless of when that wiring lands, this module builds
its own URLConf (`config.urls` + `apps.teams.urls`) and activates it via
pytest-django's `urls` marker, pointing at this module itself.
"""

import pytest
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone, translation

from apps.accounts.models import Roles, User
from apps.common.tests.helpers import EMAIL_DOMAIN
from apps.competitions.models import SeasonStatus
from apps.competitions.services import create_season_with_defaults
from apps.institutions.models import Institution
from apps.notifications.models import Notification
from apps.teams.models import Coach, Team, TeamMember, TeamStatus
from apps.teams.views import _build_checklist

pytestmark = [
    pytest.mark.django_db,
]

PASSWORD = "correct-horse-battery"
REP_EMAIL = f"rep@{EMAIL_DOMAIN}"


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
def rep_user() -> User:
    # Manzil TASDIQLANGAN: tasdiqlanmagan hisob ariza topshira olmaydi
    # (FR-AUTH-002, `apps.accounts.services.require_verified_email`).
    return User.objects.create_user(
        email=REP_EMAIL,
        password=PASSWORD,
        role=Roles.TEAM,
        email_verified_at=timezone.now(),
    )


@pytest.fixture
def rep(client, rep_user):
    """A logged-in team representative. There is no verification step any more."""
    client.force_login(rep_user)
    return rep_user


def make_member(team: Team, index: int = 0, **overrides) -> TeamMember:
    fields = {
        "team": team,
        "first_name": f"Name{index}",
        "last_name": f"Surname{index}",
        "email": f"member{index}@{EMAIL_DOMAIN}",
        "study_level": "bachelor",
    }
    fields.update(overrides)
    return TeamMember.objects.create(**fields)


# -- Sign-up (FR-TEAM-001) ------------------------------------------------------


def test_signup_logs_user_in_immediately(client, season):
    response = client.post(
        reverse("teams:signup"),
        {
            "email": f"ada@{EMAIL_DOMAIN}",
            "first_name": "Ada",
            "last_name": "Lovelace",
            "password1": "a-very-strong-passw0rd",
            "password2": "a-very-strong-passw0rd",
        },
    )

    assert response.status_code == 302
    assert response.url == reverse("teams:dashboard")

    user = User.objects.get(email=f"ada@{EMAIL_DOMAIN}")
    assert user.role == Roles.TEAM
    assert user.check_password("a-very-strong-passw0rd")
    # No verification gate: the account is usable at once.
    assert client.session.get("_auth_user_id") == str(user.pk)


def test_signup_creates_a_welcome_notification_instead_of_an_email(client, season):
    client.post(
        reverse("teams:signup"),
        {
            "email": f"ada@{EMAIL_DOMAIN}",
            "first_name": "Ada",
            "last_name": "Lovelace",
            "password1": "a-very-strong-passw0rd",
            "password2": "a-very-strong-passw0rd",
        },
    )

    user = User.objects.get(email=f"ada@{EMAIL_DOMAIN}")
    assert Notification.objects.filter(user=user, type="account").exists()


def test_signup_accepts_mixed_case_email_and_stores_normalized(client, season):
    response = client.post(
        reverse("teams:signup"),
        {
            "email": "Ada.Lovelace@Example.TEST",
            "first_name": "Ada",
            "last_name": "Lovelace",
            "password1": "a-very-strong-passw0rd",
            "password2": "a-very-strong-passw0rd",
        },
    )

    assert response.status_code == 302
    assert User.objects.filter(email="ada.lovelace@example.test").exists()


def test_signup_rejects_duplicate_email(client, season, rep_user):
    response = client.post(
        reverse("teams:signup"),
        {
            "email": REP_EMAIL.upper(),  # same address as `rep_user`, written in a different case
            "first_name": "Ada",
            "last_name": "Lovelace",
            "password1": "a-very-strong-passw0rd",
            "password2": "a-very-strong-passw0rd",
        },
    )

    assert response.status_code == 200
    assert response.context["form"].errors["email"]
    assert User.objects.filter(email=REP_EMAIL).count() == 1


def test_signup_rejects_invalid_email(client, season):
    response = client.post(
        reverse("teams:signup"),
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
    response = client.get(reverse("teams:signup"))
    assert "phone" not in response.context["form"].fields


def test_signup_shows_registration_closed_notice_without_current_season(client):
    response = client.get(reverse("teams:signup"))
    assert response.status_code == 200
    assert response.context["registration_closed_notice"] is True


# -- Access control ---------------------------------------------------------


def test_dashboard_requires_login(client):
    response = client.get(reverse("teams:dashboard"))
    assert response.status_code == 302
    assert reverse("accounts:login") in response.url


def test_logged_in_rep_reaches_the_dashboard_without_any_verification_step(client, rep_user):
    client.force_login(rep_user)
    response = client.get(reverse("teams:dashboard"))
    assert response.status_code == 200


def test_approved_team_dashboard_links_to_its_work_pages(client, season, rep):
    """Savol, memorandum, jadval va e'tiroz sahifalari kabinetdan ochilishi kerak —
    ilgari ularga havola hech qayerda yo'q edi, manzilni qo'lda terish kerak edi."""
    team = Team.objects.create(
        season=season,
        name="Team Alpha",
        representative_user=rep,
        consent_confirmed=True,
        status=TeamStatus.APPROVED,
    )
    assert team.status == TeamStatus.APPROVED

    body = client.get(reverse("teams:dashboard")).content.decode()

    for url_name in (
        "cases:questions",
        "memorandums:overview",
        "oral_rounds:team-schedule",
        "appeals:list",
    ):
        assert reverse(url_name) in body, url_name


def test_judge_gets_403_on_team_dashboard(client, season):
    judge = User.objects.create_user(
        email=f"judge@{EMAIL_DOMAIN}", password=PASSWORD, role=Roles.JUDGE
    )
    client.force_login(judge)

    response = client.get(reverse("teams:dashboard"))
    assert response.status_code == 403


# -- Team creation ------------------------------------------------------------


def test_rep_can_create_team(client, season, rep):
    response = client.post(
        reverse("teams:apply"),
        {
            "name": "Team Alpha",
            "institution": "Tashkent State University of Law",
            "country": "Uzbekistan",
            "city": "Tashkent",
            "contact_email": f"team-contact@{EMAIL_DOMAIN}",
            "consent_confirmed": "on",
        },
    )

    assert response.status_code == 302
    assert response.url == reverse("teams:dashboard")

    team = Team.objects.get(representative_user=rep, season=season)
    assert team.name == "Team Alpha"
    assert team.status == TeamStatus.DRAFT
    assert team.institution is not None
    assert team.institution.name == "Tashkent State University of Law"
    institutions = Institution.objects.filter(normalized_name="tashkent state university of law")
    assert institutions.count() == 1


# -- Members ------------------------------------------------------------------


def test_member_add_works(client, season, rep):
    team = Team.objects.create(
        season=season,
        name="Team Alpha",
        representative_user=rep,
    )

    response = client.post(
        reverse("teams:member-add"),
        {
            "first_name": "John",
            "last_name": "Doe",
            "email": "John.Doe@Example.TEST",
            "study_level": "bachelor",
        },
    )

    assert response.status_code == 302
    assert response.url == reverse("teams:members")
    assert team.members.filter(is_active=True).count() == 1
    member = team.members.get()
    assert member.email == "john.doe@example.test"  # normalized (case-folded) on the way in


def test_member_deactivate_soft_deletes(client, season, rep):
    team = Team.objects.create(
        season=season,
        name="Team Alpha",
        representative_user=rep,
    )
    member = make_member(team, 0)

    response = client.post(reverse("teams:member-remove", args=[member.pk]))

    assert response.status_code == 302
    member.refresh_from_db()
    assert member.is_active is False


# -- Submit (FR-TEAM-002, FR-TEAM-007) -------------------------------------------


def test_submit_with_one_member_shows_validation_error(client, season, rep):
    team = Team.objects.create(
        season=season,
        name="Team Alpha",
        representative_user=rep,
        consent_confirmed=True,
    )
    make_member(team, 0)

    response = client.post(reverse("teams:submit"), follow=True)

    assert response.status_code == 200
    messages = [str(m) for m in response.context["messages"]]
    assert any("at least 2" in message for message in messages)

    team.refresh_from_db()
    assert team.status == TeamStatus.DRAFT
    assert team.submitted_at is None


def test_submit_with_two_members_and_consent_succeeds(client, season, rep):
    team = Team.objects.create(
        season=season,
        name="Team Alpha",
        representative_user=rep,
        consent_confirmed=True,
    )
    make_member(team, 0)
    make_member(team, 1)

    response = client.post(reverse("teams:submit"), follow=True)

    assert response.status_code == 200
    messages = [str(m) for m in response.context["messages"]]
    assert "Application submitted" in messages

    team.refresh_from_db()
    assert team.status == TeamStatus.SUBMITTED
    assert team.submitted_at is not None


# -- Coach --------------------------------------------------------------------


def test_coach_create_and_update(client, season, rep):
    team = Team.objects.create(
        season=season,
        name="Team Alpha",
        representative_user=rep,
    )

    coach_data = {
        "first_name": "Coach",
        "last_name": "One",
        "position": "",
        "institution": "",
        "email": "",
    }
    response = client.post(reverse("teams:coach"), coach_data)
    assert response.status_code == 302
    assert Coach.objects.filter(team=team).count() == 1


# -- Email maydoni (NormalizedEmailField) ---------------------------------------
#
# Manzil doim kichik harfda saqlanadi — foydalanuvchi uni qanday yozganidan
# qat'i nazar (`apps/common/form_fields.py`).


def test_team_contact_email_is_stored_normalized(client, season, rep):
    """Ilgari `Team.contact_email` xom holda saqlanardi; endi u ham boshqa
    manzillar kabi kichik harfda saqlanadi."""
    response = client.post(
        reverse("teams:apply"),
        {
            "name": "Team Alpha",
            "institution": "Tashkent State University of Law",
            "contact_email": "Team.Contact@Example.TEST",
            "consent_confirmed": "on",
        },
    )

    assert response.status_code == 302
    team = Team.objects.get(representative_user=rep, season=season)
    assert team.contact_email == "team.contact@example.test"


def test_team_contact_email_may_be_left_empty(client, season, rep):
    """Ixtiyoriy maydon — bo'sh qoldirilsa forma yiqilmaydi."""
    response = client.post(
        reverse("teams:apply"),
        {
            "name": "Team Alpha",
            "institution": "Tashkent State University of Law",
            "contact_email": "",
            "consent_confirmed": "on",
        },
    )

    assert response.status_code == 302
    assert Team.objects.get(representative_user=rep, season=season).contact_email == ""


def test_team_form_rejects_an_invalid_contact_email(client, season, rep):
    response = client.post(
        reverse("teams:apply"),
        {
            "name": "Team Alpha",
            "institution": "Tashkent State University of Law",
            "contact_email": "not-an-email",
            "consent_confirmed": "on",
        },
    )

    assert response.status_code == 200
    assert response.context["form"].errors["contact_email"]
    assert not Team.objects.filter(representative_user=rep).exists()


def test_coach_email_is_stored_normalized(client, season, rep):
    Team.objects.create(season=season, name="Team Alpha", representative_user=rep)

    response = client.post(
        reverse("teams:coach"),
        {
            "first_name": "Coach",
            "last_name": "One",
            "position": "",
            "institution": "",
            "email": "Coach.One@Example.TEST",
        },
    )

    assert response.status_code == 302
    assert Coach.objects.get().email == "coach.one@example.test"


@pytest.fixture
def fresh_rate_limit():
    """`/register/` uchun soatiga 10 ta POST (`apps.common.middleware`), va
    hisoblagich butun test sessiyasi bo'ylab bitta — jamoa va hakam
    ro'yxatlari bir prefiksni bo'lishadi. Bu yerdagi testlar rate limitni emas,
    email maydonini sinaydi, shuning uchun hisoblagich oldindan tozalanadi.
    """
    cache.clear()
    yield


def test_signup_case_folds_email_and_allows_sign_in_with_either_spelling(
    client, season, fresh_rate_limit
):
    """Manzil bazada doim kichik harfda saqlanadi, lekin kirishda registr
    ahamiyatsiz: `Alice@Example.COM` bilan ro'yxatdan o'tgan odam
    `ALICE@example.com` bilan ham kira oladi (`EmailAuthenticationForm`,
    `apps/accounts/forms.py`)."""
    client.post(
        reverse("teams:signup"),
        {
            "email": "Alice@Example.COM",
            "first_name": "Alice",
            "last_name": "Liddell",
            "password1": "a-very-strong-passw0rd",
            "password2": "a-very-strong-passw0rd",
        },
    )
    client.logout()

    user = User.objects.get(email="alice@example.com")

    response = client.post(
        reverse("accounts:login"),
        {"username": "ALICE@example.com", "password": "a-very-strong-passw0rd"},
    )

    assert response.status_code == 302
    assert client.session.get("_auth_user_id") == str(user.pk)


# -- The country field starts filled in ---------------------------------------


def test_a_new_application_offers_the_host_country(client, season, rep):
    response = client.get(reverse("teams:apply"))

    assert response.context["form"]["country"].value() == "Uzbekistan"


def test_editing_keeps_the_country_the_institution_already_has(client, season, rep):
    institution = Institution.objects.create(name="Almaty Law School", country="Kazakhstan")
    Team.objects.create(
        season=season, name="Steppe Advocates", representative_user=rep, institution=institution
    )

    response = client.get(reverse("teams:edit"))

    assert response.context["form"]["country"].value() == "Kazakhstan"


def test_the_checklist_names_tasks_and_never_claims_they_are_done(season, rep_user):
    """Sabab `apps/judges/tests/test_judge_ui.py` dagi bir xil nomli testda."""
    institution = Institution.objects.create(name="Bukhara State University")
    team = Team.objects.create(
        season=season,
        representative_user=rep_user,
        institution=institution,
        name="Oxus Advocates",
    )

    with translation.override("en"):
        labels = [str(item["label"]) for item in _build_checklist(team, [])]

    assert labels == [
        "Fill in the team info",
        "Members (2–4)",
        "Add a coach",
        "Upload member documents",
        "Submit application",
    ]

    team.status = TeamStatus.SUBMITTED
    team.save()
    Coach.objects.create(team=team, first_name="Nodira", last_name="Karimova")

    with translation.override("en"):
        assert [str(item["label"]) for item in _build_checklist(team, [])] == labels

"""`{% edit_link %}` tegi va rol xossalari (TZ §18.2, §18.3).

Qalamcha ochiq saytda faqat administratorga ko'rinadi va joriy tilni forma bilan
birga olib ketadi. Ko'rinishning o'zi himoya emas — nishon view baribir serverda
tekshiradi — lekin uni noto'g'ri auditoriyaga ko'rsatish anonimlik chegarasiga
yaqinlashadi, shuning uchun testlar bilan qulflanadi.
"""

import pytest
from django.template import Context, Template
from django.test import RequestFactory
from django.utils import translation

from apps.accounts.models import Roles, User
from apps.common.tests.helpers import email_for_role

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"

TEMPLATE = "{% load ui %}{% edit_link 'content_mgmt:news_list' %}"


def make_user(role: str) -> User:
    return User.objects.create_user(email=email_for_role(role), password=PASSWORD, role=role)


def render_for(user) -> str:
    request = RequestFactory().get("/")
    request.user = user
    return Template(TEMPLATE).render(Context({"request": request}))


# -- Rol xossalari ----------------------------------------------------------


@pytest.mark.parametrize(
    ("role", "management", "site"),
    [
        (Roles.TEAM, False, False),
        (Roles.JUDGE, False, False),
        (Roles.ADMIN, True, False),
        (Roles.SUPERADMIN, True, True),
    ],
)
def test_role_properties(role, management, site):
    user = make_user(role)

    assert user.is_management_staff is management
    assert user.is_site_admin is site


def test_superuser_flag_grants_both_regardless_of_role():
    user = make_user(Roles.TEAM)
    user.is_superuser = True

    assert user.is_management_staff is True
    assert user.is_site_admin is True


# -- Kimga ko'rinadi --------------------------------------------------------


def test_admin_sees_the_pencil():
    html = render_for(make_user(Roles.ADMIN))

    assert "data-edit-link" in html
    assert "/management/news/" in html


@pytest.mark.parametrize("role", [Roles.TEAM, Roles.JUDGE])
def test_participants_never_see_the_pencil(role):
    assert render_for(make_user(role)) == ""


def test_anonymous_visitor_never_sees_the_pencil():
    from django.contrib.auth.models import AnonymousUser

    assert render_for(AnonymousUser()) == ""


def test_missing_request_renders_nothing():
    # Kontekst protsessorisiz render qilinsa ham sahifa buzilmasin.
    assert Template(TEMPLATE).render(Context({})) == ""


# -- Til uzatilishi ---------------------------------------------------------


@pytest.mark.parametrize("code", ["uz", "ru", "en"])
def test_link_carries_the_active_language(code):
    user = make_user(Roles.ADMIN)

    with translation.override(code):
        html = render_for(user)

    assert f"?lang={code}" in html


def test_label_can_be_overridden():
    html = Template(
        "{% load ui %}{% edit_link 'content_mgmt:news_list' label='Yangilikni tahrirlash' %}"
    ).render(Context({"request": _admin_request()}))

    assert "Yangilikni tahrirlash" in html


def _admin_request():
    request = RequestFactory().get("/")
    request.user = make_user(Roles.ADMIN)
    return request

"""Management panel access control (TZ §18.2) + a content CRUD smoke test."""

import base64

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.accounts.models import Roles, User
from apps.common.tests.helpers import email_for_role
from apps.content.models import Sponsor

pytestmark = pytest.mark.django_db

PASSWORD = "correct-horse-battery"

# 1x1 transparent PNG — Django's ImageField requires Pillow-decodable image bytes.
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def _make_user(role: str, **overrides) -> User:
    user_email = overrides.pop("email", None) or email_for_role(role)
    return User.objects.create_user(email=user_email, password=PASSWORD, role=role, **overrides)


# -- Dashboard access ---------------------------------------------------------


def test_anonymous_user_redirected_to_login(client):
    response = client.get(reverse("common:management-dashboard"))

    assert response.status_code == 302
    assert response.url.startswith(reverse("accounts:login"))


def test_team_role_forbidden(client):
    user = _make_user(Roles.TEAM)
    client.force_login(user)

    response = client.get(reverse("common:management-dashboard"))

    assert response.status_code == 403


def test_admin_role_allowed(client):
    user = _make_user(Roles.ADMIN)
    client.force_login(user)

    response = client.get(reverse("common:management-dashboard"))

    assert response.status_code == 200


# -- Content CRUD smoke test ---------------------------------------------------


def test_admin_creates_sponsor_via_post(client, tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    admin = _make_user(Roles.ADMIN)
    client.force_login(admin)

    response = client.post(
        reverse("content_mgmt:sponsors_create"),
        {
            "name": "Acme Legal",
            "logo": SimpleUploadedFile("logo.png", TINY_PNG, content_type="image/png"),
            "website": "https://acme.example.com",
            "description_uz": "Musobaqaning oltin homiysi.",
            "description_ru": "Золотой спонсор соревнования.",
            "description_en": "Gold sponsor of the competition.",
            "level": "gold",
            "display_order": "0",
            "is_active": "on",
        },
    )

    assert response.status_code == 302
    sponsor = Sponsor.objects.get(name="Acme Legal", level="gold")
    assert sponsor.description_uz == "Musobaqaning oltin homiysi."
    assert sponsor.description_ru == "Золотой спонсор соревнования."
    assert sponsor.description_en == "Gold sponsor of the competition."

    list_response = client.get(reverse("content_mgmt:sponsors_list"))
    assert list_response.status_code == 200
    assert "Acme Legal" in list_response.content.decode()

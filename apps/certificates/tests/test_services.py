import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.accounts.models import Roles, User
from apps.certificates import services
from apps.certificates.models import Certificate, CertificateType
from apps.common.tests.helpers import ADMIN_PREFIX, next_phone
from apps.competitions.services import create_season_with_defaults

pytestmark = pytest.mark.django_db


@pytest.fixture
def season():
    return create_season_with_defaults(name="Season 2026", year=2026, slug="s26")


@pytest.fixture
def admin():
    return User.objects.create_user(phone=next_phone(ADMIN_PREFIX), password="x", role=Roles.ADMIN)


def test_generate_certificate_pdf(season, admin):
    certificate = services.generate_certificate(
        season=season,
        recipient_type=CertificateType.PARTICIPANT,
        recipient_name="Aziz Karimov",
        team_or_institution="IDL-2026-A0001",
        actor=admin,
    )
    assert certificate.serial_number == "IDL-2026-C00001"
    assert len(certificate.verification_code) == 32
    with certificate.pdf_file.open("rb") as fh:
        head = fh.read(5)
    assert head == b"%PDF-"


def test_serials_increment(season, admin):
    for i in range(2):
        services.generate_certificate(
            season=season,
            recipient_type=CertificateType.JUDGE,
            recipient_name=f"Judge {i}",
            actor=admin,
        )
    serials = set(Certificate.objects.values_list("serial_number", flat=True))
    assert serials == {"IDL-2026-C00001", "IDL-2026-C00002"}


def test_verify_by_serial_and_code(season, admin):
    certificate = services.generate_certificate(
        season=season,
        recipient_type=CertificateType.COACH,
        recipient_name="Coach Name",
        actor=admin,
    )
    assert services.verify_certificate(certificate.serial_number) == certificate
    assert services.verify_certificate(certificate.verification_code) == certificate
    assert services.verify_certificate("IDL-9999-C99999") is None


def test_revoke_requires_reason_and_shows_on_verify_page(season, admin, client):
    certificate = services.generate_certificate(
        season=season,
        recipient_type=CertificateType.WINNER,
        recipient_name="Winner Team",
        award_title="Competition Champion",
        actor=admin,
    )
    with pytest.raises(ValidationError):
        services.revoke_certificate(certificate, admin, reason=" ")
    services.revoke_certificate(certificate, admin, reason="issued in error")
    assert not certificate.is_valid

    response = client.get(reverse("certificates:verify"), {"code": certificate.serial_number})
    assert b"revoked" in response.content.lower()


def test_public_verify_page(season, admin, client):
    certificate = services.generate_certificate(
        season=season,
        recipient_type=CertificateType.PARTICIPANT,
        recipient_name="Publicly Verifiable",
        actor=admin,
    )
    response = client.get(reverse("certificates:verify"), {"code": certificate.verification_code})
    assert response.status_code == 200
    assert b"Valid certificate" in response.content
    assert b"Publicly Verifiable" in response.content

    download = client.get(reverse("certificates:download", args=[certificate.verification_code]))
    assert download.status_code == 200

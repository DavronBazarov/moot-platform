from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.models import BaseModel
from apps.common.storages import private_storage
from apps.competitions.models import Season


class CertificateType(models.TextChoices):
    """TZ FR-CER-001: qabul qiluvchi toifalari."""

    PARTICIPANT = "participant", _("Participant")
    COACH = "coach", _("Coach")
    JUDGE = "judge", _("Judge")
    EXPERT = "expert", _("Expert")
    ORGANIZER = "organizer", _("Organizer")
    WINNER = "winner", _("Winner / Award")


class CertificateTemplate(BaseModel):
    """TZ FR-CER-003: HTML asosli shablon (WeasyPrint bilan PDF)."""

    season = models.ForeignKey(
        Season,
        verbose_name=_("season"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="cert_templates",
    )
    name = models.CharField(_("name"), max_length=255)
    type = models.CharField(
        _("type"),
        max_length=20,
        choices=CertificateType.choices,
        default=CertificateType.PARTICIPANT,
    )
    html_template = models.TextField(
        _("HTML template"),
        help_text=_(
            "Django template: {{ recipient_name }}, {{ role }}, {{ team_name }}, "
            "{{ season_name }}, {{ award_title }}, {{ serial_number }}, {{ qr_data_uri }}"
        ),
    )
    background_file = models.ImageField(
        _("background image"), upload_to="cert_backgrounds/", null=True, blank=True
    )
    is_active = models.BooleanField(_("active"), default=True)

    def __str__(self) -> str:
        return self.name


class Certificate(BaseModel):
    """TZ FR-CER-002..005: yagona raqam + QR bilan tekshiriladigan sertifikat."""

    season = models.ForeignKey(Season, on_delete=models.CASCADE, related_name="certificates")
    recipient_type = models.CharField(max_length=20, choices=CertificateType.choices)
    recipient_name = models.CharField(max_length=255)
    # Email loyihadan olib tashlangan — qabul qiluvchini `recipient_reference`
    # (TeamMember/Judge/Coach ID) aniqlaydi, sertifikat esa kabinetdan olinadi.
    recipient_reference = models.CharField(
        max_length=64, blank=True, help_text=_("TeamMember/Judge/Coach ID (optional)")
    )
    team_or_institution = models.CharField(max_length=255, blank=True)
    award_title = models.CharField(max_length=255, blank=True)
    serial_number = models.CharField(max_length=30, unique=True)
    verification_code = models.CharField(max_length=64, unique=True)
    pdf_file = models.FileField(storage=private_storage, upload_to="certificates/%Y/")
    issued_at = models.DateTimeField(auto_now_add=True)
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoke_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-issued_at"]

    @property
    def is_valid(self) -> bool:
        return self.revoked_at is None

    def __str__(self) -> str:
        return f"{self.serial_number} — {self.recipient_name}"

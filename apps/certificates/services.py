"""Sertifikat generatsiyasi: WeasyPrint PDF + QR + seriya raqami (TZ FR-CER)."""

import base64
import io
import secrets

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.template import Context, Template
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.audit.services import log_action
from apps.certificates.models import Certificate, CertificateTemplate

DEFAULT_TEMPLATE_HTML = """
<html>
<head><style>
  @page { size: A4 landscape; margin: 2cm; }
  body { font-family: 'DejaVu Sans', sans-serif; text-align: center; color: #1e293b; }
  .frame { border: 6px double #1e3a5f; padding: 40px; height: 90%; }
  h1 { font-size: 30px; letter-spacing: 2px; color: #1e3a5f; }
  .name { font-size: 26px; font-weight: bold; margin: 24px 0 8px; }
  .role { font-size: 15px; color: #475569; }
  .award { font-size: 18px; margin-top: 12px; color: #92400e; }
  .meta { margin-top: 30px; font-size: 11px; color: #64748b; }
  img.qr { width: 90px; height: 90px; margin-top: 14px; }
</style></head>
<body>
  <div class="frame">
    <h1>INTERNATIONAL DIGITAL LAW MOOT</h1>
    <p class="role">Tashkent State University of Law</p>
    <p style="margin-top:34px;">This certificate is proudly presented to</p>
    <p class="name">{{ recipient_name }}</p>
    <p class="role">{{ role }}{% if team_name %} — {{ team_name }}{% endif %}</p>
    {% if award_title %}<p class="award">{{ award_title }}</p>{% endif %}
    <p class="meta">
      {{ season_name }} &middot; Certificate No. {{ serial_number }}<br>
      Verify at: {{ verify_url }}
    </p>
    <img class="qr" src="{{ qr_data_uri }}" alt="QR">
  </div>
</body>
</html>
"""


def _next_serial(season) -> str:
    """Keyingi seriya raqami. Poyga holatida takrorlanmasligi uchun eng katta
    mavjud raqamdan hisoblanadi; yakuniy himoya — unique constraint + retry."""
    last = (
        Certificate.objects.filter(season=season)
        .order_by("-serial_number")
        .values_list("serial_number", flat=True)
        .first()
    )
    next_number = 1
    if last:
        try:
            next_number = int(last.rsplit("C", 1)[-1]) + 1
        except ValueError:
            next_number = Certificate.objects.filter(season=season).count() + 1
    return f"IDL-{season.year}-C{next_number:05d}"


def _qr_data_uri(url: str) -> str:
    import qrcode

    image = qrcode.make(url, box_size=6, border=2)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def _blocked_url_fetcher(url: str):
    """XAVFSIZLIK: shablon ichidan tashqi/lokal resurs o'qishni taqiqlaydi.

    Aks holda admin `<img src="file:///app/.env">` yozib SECRET_KEY ni PDF ichida
    o'qib olishi mumkin edi (LFI → sessiya soxtalashtirish).
    """
    import weasyprint

    if not url.startswith("data:"):
        raise ValueError(f"External resources are not allowed in certificate templates: {url}")
    return weasyprint.default_url_fetcher(url)


def render_certificate_pdf(context: dict, template: CertificateTemplate | None = None) -> bytes:
    from weasyprint import HTML

    html_source = template.html_template if template else DEFAULT_TEMPLATE_HTML
    html = Template(html_source).render(Context(context))
    return HTML(string=html, url_fetcher=_blocked_url_fetcher).write_pdf()


def generate_certificate(
    *,
    season,
    recipient_type: str,
    recipient_name: str,
    actor,
    role_label: str = "",
    recipient_email: str = "",
    recipient_reference: str = "",
    team_or_institution: str = "",
    award_title: str = "",
    template: CertificateTemplate | None = None,
    base_url: str = "",
    request=None,
) -> Certificate:
    """FR-CER-002,003: bitta sertifikat generatsiyasi (idempotent emas — har chaqiruv yangi)."""
    if not recipient_name.strip():
        raise ValidationError(_("Recipient name is required."))
    with transaction.atomic():
        serial = _next_serial(season)
        verification_code = secrets.token_hex(16)
        verify_path = reverse("certificates:verify") + f"?code={verification_code}"
        verify_url = (base_url.rstrip("/") + verify_path) if base_url else verify_path
        context = {
            "recipient_name": recipient_name,
            "role": role_label or recipient_type.title(),
            "team_name": team_or_institution,
            "season_name": season.name,
            "award_title": award_title,
            "serial_number": serial,
            "verify_url": verify_url,
            "qr_data_uri": _qr_data_uri(verify_url),
        }
        pdf_bytes = render_certificate_pdf(context, template)
        certificate = Certificate(
            season=season,
            recipient_type=recipient_type,
            recipient_name=recipient_name,
            recipient_email=recipient_email,
            recipient_reference=recipient_reference,
            team_or_institution=team_or_institution,
            award_title=award_title,
            serial_number=serial,
            verification_code=verification_code,
            issued_by=actor,
        )
        certificate.pdf_file.save(f"{serial}.pdf", ContentFile(pdf_bytes), save=False)
        certificate.save()
        log_action(
            actor=actor,
            action="certificate.issued",
            obj=certificate,
            after={"serial": serial, "recipient": recipient_name},
            request=request,
        )
    return certificate


def revoke_certificate(certificate: Certificate, actor, reason: str, request=None) -> Certificate:
    """FR-CER-005: bekor qilish — 'revoked' holatda saqlanadi."""
    if not reason.strip():
        raise ValidationError(_("Reason is required to revoke a certificate."))
    certificate.revoked_at = timezone.now()
    certificate.revoke_reason = reason
    certificate.save(update_fields=["revoked_at", "revoke_reason", "updated_at"])
    log_action(
        actor=actor,
        action="certificate.revoked",
        obj=certificate,
        reason=reason,
        request=request,
    )
    return certificate


def verify_certificate(code_or_serial: str) -> Certificate | None:
    """FR-CER-004: tekshirish sahifasi uchun — raqam yoki QR kodi bo'yicha.

    Sahifa faqat minimal ma'lumot ko'rsatadi; PDF yuklab olish uchun
    `get_certificate_by_code` ishlatiladi (seriya raqami taxmin qilinadi).
    """
    value = code_or_serial.strip()
    if not value:
        return None
    return (
        Certificate.objects.filter(verification_code=value).first()
        or Certificate.objects.filter(serial_number__iexact=value).first()
    )


def get_certificate_by_code(code: str) -> Certificate | None:
    """Faqat taxmin qilib bo'lmaydigan `verification_code` bo'yicha (fayl uzatish uchun).

    XAVFSIZLIK: seriya raqami ketma-ket (IDL-YYYY-CNNNNN) — u bilan yuklab olishga
    ruxsat berilsa, PDFlarni sanab chiqib ism↔shifr bog'lanishini oshkor qilish
    mumkin bo'lardi (TZ §18.3 anonimlik buzilishi).
    """
    value = code.strip()
    if not value:
        return None
    return Certificate.objects.filter(verification_code=value).first()

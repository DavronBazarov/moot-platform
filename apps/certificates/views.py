"""Ochiq sertifikat tekshiruvi va code-gated yuklab olish (TZ FR-CER-004)."""

from django.http import FileResponse, Http404
from django.shortcuts import render

from apps.certificates.services import get_certificate_by_code, verify_certificate


def verify(request):
    code = request.GET.get("code", "").strip()
    certificate = verify_certificate(code) if code else None
    return render(
        request,
        "certificates/verify.html",
        {"code": code, "certificate": certificate, "searched": bool(code)},
    )


def download(request, code: str):
    # Faqat QR/verification kodi qabul qilinadi — seriya raqami bilan emas (§18.3)
    certificate = get_certificate_by_code(code)
    if certificate is None or not certificate.is_valid or not certificate.pdf_file:
        raise Http404
    return FileResponse(
        certificate.pdf_file.open("rb"),
        as_attachment=True,
        filename=f"{certificate.serial_number}.pdf",
    )

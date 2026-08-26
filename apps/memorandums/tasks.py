"""Fon vazifalari: antivirus skan va metadata anonimlik tekshiruvi (FR-MEM-005, §18.4)."""

import io
import re

from celery import shared_task
from django.conf import settings


def _clamav_scan(file_field) -> str:
    """ClamAV orqali skan.

    XAVFSIZLIK: production'da o'chiq bo'lsa FAIL-CLOSED — 'error' qaytariladi,
    ya'ni fayl faol versiyaga aylanmaydi va hakamga berilmaydi. Faqat DEBUG
    rejimida (lokal ishlab chiqish) skansiz 'clean' deb hisoblanadi.
    """
    if not getattr(settings, "CLAMAV_ENABLED", False):
        # Faqat lokal/test muhitida skansiz "clean"; production'da FAIL-CLOSED
        if getattr(settings, "CLAMAV_FAIL_OPEN", False):
            return "clean"
        return "error"
    import clamd

    scanner = clamd.ClamdNetworkSocket(
        host=settings.CLAMAV_HOST, port=settings.CLAMAV_PORT, timeout=60
    )
    with file_field.open("rb") as fh:
        result = scanner.instream(io.BytesIO(fh.read()))
    status = result.get("stream", ("ERROR",))[0]
    return {"OK": "clean", "FOUND": "infected"}.get(status, "error")


# Ommaviy pochta xizmatlari. `gmail` HECH KIMNI oshkor qilmaydi — uni
# taqiqlangan so'zga aylantirish deyarli har bir hujjatda yolg'on ogohlantirish
# berardi va ro'yxatning qiymatini yo'q qilardi. Faqat KORPORATIV (ya'ni OTM)
# domeni ma'lumot beradi.
PUBLIC_MAIL_DOMAINS = frozenset(
    {
        "gmail",
        "yandex",
        "mail",
        "outlook",
        "hotmail",
        "yahoo",
        "proton",
        "protonmail",
        "icloud",
    }
)


def _email_words(address: str) -> list[str]:
    """Manzildan taqiqlangan so'zlarni ajratadi (lokal qism + korporativ domen).

    NEGA BU YERDA — buni "ortiqcha" deb soddalashtirib tashlamang:

    Identifikator TELEFONdan EMAILga ko'chgach, skanda ilgari BO'LMAGAN teshik
    ochildi. `/Author` maydonidagi `+998901234567` hakamga hech narsa demasdi —
    na familiya, na OTM. Manzil esa BIRDANIGA IKKITASINI beradi:

    1. LOKAL QISM — familiyani ism/familiya skani ILG'AMAYDIGAN shaklda:
       qisqartma, bosh harflar, transliteratsiya (`a.karimoff@`, `karim_a@`).
       `TeamMember.last_name` = "Karimov" bo'yicha qidiruv bularni topmaydi.
    2. DOMEN — OTMni. Va bu OTM nomi bo'yicha qidiruv HECH QACHON topa
       olmaydigan yagona holat: `tsul` so'zi "Tashkent State University of Law"
       satri ichida umuman uchramaydi.

    `len > 3` qoidasi `com`, `uz`, `ru`, `edu` kabi bo'g'inlarni o'zi chetlab
    o'tadi — ular hech kimni ko'rsatmaydi (XAVFSIZLIK INVARIANTI №1, FR-MEM-005).
    """
    local, __, domain = (address or "").lower().partition("@")
    words = [w for w in re.split(r"[._+\-]", local) if len(w) > 3]
    words += [
        label for label in domain.split(".") if len(label) > 3 and label not in PUBLIC_MAIL_DOMAINS
    ]
    return words


def _forbidden_words(memorandum) -> list[str]:
    words = [w.lower() for w in re.split(r"\W+", memorandum.team.name) if len(w) > 3]
    if memorandum.team.institution:
        words += [
            w.lower() for w in re.split(r"\W+", memorandum.team.institution.name) if len(w) > 3
        ]
    # Jamoaning ochiq aloqa manzili ham o'sha OTM domenida bo'ladi.
    words += _email_words(memorandum.team.contact_email)
    members = memorandum.team.members.filter(is_active=True)
    for member in members:
        words += [member.first_name.lower(), member.last_name.lower()]
        words += _email_words(member.email)
    # Takrorlar endi odatiy hol (familiya ham manzil lokal qismida ham
    # uchraydi), aks holda admin bir xil ogohlantirishni ikki marta ko'rardi.
    return list(dict.fromkeys(w for w in words if len(w) > 3))


def _check_pdf_metadata(file_field, forbidden: list[str]) -> list[str]:
    from pypdf import PdfReader

    issues = []
    try:
        with file_field.open("rb") as fh:
            reader = PdfReader(fh)
            meta = reader.metadata or {}
            for key in ("/Author", "/Title", "/Creator", "/Producer", "/Subject"):
                value = str(meta.get(key, "") or "").lower()
                for word in forbidden:
                    if word in value:
                        issues.append(f"PDF metadata {key} contains '{word}'")
    except Exception as exc:  # skan yiqilsa ham yuklash bloklanmaydi — admin ko'radi
        issues.append(f"PDF metadata check failed: {exc}")
    return issues


def _check_docx_metadata(file_field, forbidden: list[str]) -> list[str]:
    import docx

    issues = []
    try:
        with file_field.open("rb") as fh:
            document = docx.Document(io.BytesIO(fh.read()))
            props = document.core_properties
            for prop_name in ("author", "last_modified_by", "title", "comments"):
                value = str(getattr(props, prop_name, "") or "").lower()
                for word in forbidden:
                    if word in value:
                        issues.append(f"DOCX property {prop_name} contains '{word}'")
    except Exception as exc:
        issues.append(f"DOCX metadata check failed: {exc}")
    return issues


@shared_task
def scan_version(version_id: str) -> str:
    """Versiyani skan qiladi: ClamAV + metadata; muvaffaqiyatda faol qiladi (FR-MEM-003)."""
    from apps.memorandums.models import (
        AnonymityStatus,
        MemorandumVersion,
        ScanStatus,
    )

    version = MemorandumVersion.objects.select_related("memorandum__team__institution").get(
        pk=version_id
    )
    memorandum = version.memorandum

    scan_status = _clamav_scan(version.pdf_file)
    if scan_status == "clean":
        scan_status = _clamav_scan(version.editable_file)

    forbidden = _forbidden_words(memorandum)
    issues = []
    if version.original_editable_name.lower().endswith(".docx"):
        issues += _check_docx_metadata(version.editable_file, forbidden)
    issues += _check_pdf_metadata(version.pdf_file, forbidden)

    version.malware_scan_status = ScanStatus(scan_status)
    version.metadata_check_result = {"issues": issues}
    version.save(update_fields=["malware_scan_status", "metadata_check_result", "updated_at"])

    if scan_status == "clean":
        memorandum.versions.exclude(pk=version.pk).update(is_active=False)
        version.is_active = True
        version.save(update_fields=["is_active", "updated_at"])
        memorandum.active_version = version
        memorandum.anonymity_status = AnonymityStatus.FLAGGED if issues else AnonymityStatus.PASSED
        memorandum.save(update_fields=["active_version", "anonymity_status", "updated_at"])
    return scan_status

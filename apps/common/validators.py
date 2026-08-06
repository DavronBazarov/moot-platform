"""Yuklanadigan fayllar uchun umumiy validatsiya (TZ §18.4).

Har bir maxfiy FileField shu validatorlardan foydalanadi: kengaytma allowlist,
hajm limiti va bajariladigan (executable) fayllarni taqiqlash.
"""

from pathlib import Path

from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _

DOCUMENT_EXTENSIONS = {".pdf", ".doc", ".docx", ".jpg", ".jpeg", ".png"}
EVIDENCE_EXTENSIONS = DOCUMENT_EXTENSIONS | {".xlsx", ".zip"}
PUBLIC_DOC_EXTENSIONS = {".pdf", ".doc", ".docx", ".xlsx", ".pptx", ".zip"}

# TZ §18.4: bajariladigan/skript fayllar hech qachon qabul qilinmaydi
FORBIDDEN_EXTENSIONS = {
    ".exe",
    ".dll",
    ".so",
    ".bat",
    ".cmd",
    ".com",
    ".sh",
    ".bash",
    ".ps1",
    ".js",
    ".jse",
    ".vbs",
    ".vbe",
    ".jar",
    ".msi",
    ".scr",
    ".app",
    ".php",
    ".py",
    ".rb",
    ".pl",
    ".html",
    ".htm",
    ".svg",
    ".xhtml",
}

DEFAULT_MAX_MB = 20


def validate_upload(
    uploaded_file,
    allowed_extensions: set[str] | None = None,
    max_mb: int = DEFAULT_MAX_MB,
):
    """Kengaytma, hajm va executable tekshiruvi. Formalarda clean_<field> ichida."""
    if uploaded_file is None:
        return uploaded_file
    name = getattr(uploaded_file, "name", "") or ""
    suffix = Path(name).suffix.lower()

    if suffix in FORBIDDEN_EXTENSIONS:
        raise ValidationError(
            _("Executable and script files are not allowed: %(name)s") % {"name": name}
        )
    allowed = allowed_extensions or DOCUMENT_EXTENSIONS
    if suffix not in allowed:
        raise ValidationError(
            _("File type '%(suffix)s' is not allowed. Permitted: %(allowed)s")
            % {"suffix": suffix or "(none)", "allowed": ", ".join(sorted(allowed))}
        )
    size = getattr(uploaded_file, "size", 0) or 0
    if size > max_mb * 1024 * 1024:
        raise ValidationError(
            _("File exceeds the %(max_mb)s MB limit: %(name)s") % {"max_mb": max_mb, "name": name}
        )
    return uploaded_file


def document_validator(uploaded_file):
    """Model darajasidagi validator (admin panel uchun ham)."""
    return validate_upload(uploaded_file, DOCUMENT_EXTENSIONS)


def public_document_validator(uploaded_file):
    return validate_upload(uploaded_file, PUBLIC_DOC_EXTENSIONS, max_mb=50)

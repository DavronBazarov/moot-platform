"""Memorandum fayllarini permission bilan uzatish (TZ §18.3, §18.4).

Ruxsat: jamoaning mas'ul vakili (o'z memorandumi) yoki admin/superadmin.
Hakamlar uchun alohida, xavfsiz nomlangan uzatish F7 da (biriktirma orqali) qo'shiladi.
"""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404

from apps.accounts.models import Roles
from apps.memorandums.models import MemorandumVersion, ScanStatus

FILE_FIELDS = {"pdf": "pdf_file", "editable": "editable_file"}


@login_required
def version_file(request, pk, kind: str):
    field_name = FILE_FIELDS.get(kind)
    if field_name is None:
        raise Http404
    version = get_object_or_404(MemorandumVersion.objects.select_related("memorandum__team"), pk=pk)
    user = request.user
    team = version.memorandum.team
    is_owner = team.representative_user_id == user.pk
    is_admin = user.is_superuser or user.role in (Roles.ADMIN, Roles.SUPERADMIN)
    if not (is_owner or is_admin):
        raise PermissionDenied
    # XAVFSIZLIK (TZ §18.4): skandan o'tmagan/infektsiyalangan fayl uzatilmaydi —
    # aks holda admin triaj paytida zararli faylni o'z kompyuterida ochib yuboradi.
    if version.malware_scan_status != ScanStatus.CLEAN:
        raise PermissionDenied
    file_field = getattr(version, field_name)
    if not file_field:
        raise Http404
    original = version.original_pdf_name if kind == "pdf" else version.original_editable_name
    return FileResponse(file_field.open("rb"), as_attachment=True, filename=original)

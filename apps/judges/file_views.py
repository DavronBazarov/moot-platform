"""Hakam hujjatlarini permission bilan uzatish (TZ §18.4).

Ruxsat: hujjat egasi (hakamning o'zi) yoki admin/superadmin.
"""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404

from apps.accounts.models import Roles
from apps.judges.models import JudgeDocument


@login_required
def judge_document(request, pk):
    document = get_object_or_404(JudgeDocument.objects.select_related("judge__user"), pk=pk)
    user = request.user
    is_owner = document.judge.user_id == user.pk
    is_admin = user.is_superuser or user.role in (Roles.ADMIN, Roles.SUPERADMIN)
    if not (is_owner or is_admin):
        raise PermissionDenied
    if not document.file:
        raise Http404
    return FileResponse(
        document.file.open("rb"),
        as_attachment=True,
        filename=f"judge-{document.document_type}.pdf",
    )

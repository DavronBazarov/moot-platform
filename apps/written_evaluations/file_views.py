"""Hakam uchun memorandum faylini XAVFSIZ nom bilan uzatish (TZ §18.3).

Faqat faol biriktirilgan hakam ko'radi; fayl nomi shifr asosida qayta nomlanadi —
original nom hech qachon hakamga ko'rsatilmaydi.
"""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404

from apps.memorandums.models import AnonymityStatus
from apps.written_evaluations.models import AssignmentStatus, WrittenAssignment


@login_required
def assigned_memorandum_pdf(request, assignment_id):
    assignment = get_object_or_404(
        WrittenAssignment.objects.select_related(
            "judge__user", "memorandum__team", "memorandum__active_version"
        ),
        pk=assignment_id,
    )
    if assignment.judge.user_id != request.user.pk:
        raise PermissionDenied
    if assignment.status not in (AssignmentStatus.ASSIGNED, AssignmentStatus.COMPLETED):
        raise PermissionDenied
    # XAVFSIZLIK (TZ §18.3): anonimlik tekshiruvidan o'tmagan fayl hakamga BERILMAYDI —
    # metadata skani jamoa/OTM/a'zo nomini topgan bo'lsa, admin ko'rib chiqmaguncha yopiq.
    if assignment.memorandum.anonymity_status != AnonymityStatus.PASSED:
        raise PermissionDenied
    version = assignment.memorandum.active_version
    if version is None or not version.pdf_file:
        raise Http404
    memorandum = assignment.memorandum
    safe_name = f"{memorandum.team.anonymous_code}-{memorandum.side}-v{version.version_number}.pdf"
    return FileResponse(version.pdf_file.open("rb"), as_attachment=True, filename=safe_name)

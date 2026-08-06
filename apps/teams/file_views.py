"""Maxfiy jamoa hujjatlarini permission bilan uzatish (TZ §18.4).

Fayl hech qachon ochiq URL orqali berilmaydi — faqat shu view orqali:
jamoaning mas'ul vakili (o'ziniki) yoki admin/superadmin.
"""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404

from apps.accounts.models import Roles
from apps.teams.models import TeamChangeRequest, TeamMember

DOC_FIELDS = {"student": "student_document", "translated": "translated_document"}


def _can_access_team(user, team) -> bool:
    if user.is_superuser or user.role in (Roles.ADMIN, Roles.SUPERADMIN):
        return True
    return team.representative_user_id == user.pk


def _serve(file_field, download_name: str) -> FileResponse:
    if not file_field:
        raise Http404
    response = FileResponse(file_field.open("rb"), as_attachment=True, filename=download_name)
    return response


@login_required
def member_document(request, member_id, doc_type: str):
    field_name = DOC_FIELDS.get(doc_type)
    if field_name is None:
        raise Http404
    member = get_object_or_404(TeamMember.objects.select_related("team"), pk=member_id)
    if not _can_access_team(request.user, member.team):
        raise PermissionDenied
    file_field = getattr(member, field_name)
    return _serve(file_field, f"{doc_type}-document-{member.last_name}.pdf")


@login_required
def change_request_document(request, pk):
    change_request = get_object_or_404(TeamChangeRequest.objects.select_related("team"), pk=pk)
    if not _can_access_team(request.user, change_request.team):
        raise PermissionDenied
    return _serve(change_request.document, "change-request-document.pdf")

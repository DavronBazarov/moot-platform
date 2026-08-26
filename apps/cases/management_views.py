"""Admin-facing case/fabula & clarifications management UI (TZ FR-CLA-001..005).

New file — apps/cases/{models,services,forms,views,urls}.py are owned by
another agent and are left untouched. Every view enforces server-side
permission checks via RoleRequiredMixin (TZ §18.2 — hiding a button is not
protection). Status/publish transitions with domain rules go through
apps.cases.services (publish_case_file, set_question_status, publish_batch) —
this module never mutates those fields directly. Plain CRUD (case file /
batch metadata, adding or removing a clarification) has no corresponding
service and is done directly, mirroring apps/content/management_views.py.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.accounts.models import Roles
from apps.cases import services
from apps.cases.management_forms import (
    CaseFileForm,
    ClarificationBatchForm,
    ClarificationForm,
    QuestionStatusForm,
)
from apps.cases.models import (
    CaseFile,
    Clarification,
    ClarificationBatch,
    ClarificationQuestion,
    QuestionStatus,
)
from apps.common.permissions import RoleRequiredMixin
from apps.competitions.models import Season
from apps.content.management_views import SearchableListView

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)
PAGE_SIZE = 20


class ManagementRoleMixin(RoleRequiredMixin):
    allowed_roles = MANAGEMENT_ROLES


def _error_text(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        return " ".join(exc.messages)
    return str(exc)


def _final_published_season_ids(exclude_pk=None) -> set:
    """Season ids that already have a published `is_final=True` case file."""
    queryset = CaseFile.objects.filter(is_final=True, published_at__isnull=False)
    if exclude_pk is not None:
        queryset = queryset.exclude(pk=exclude_pk)
    return set(queryset.values_list("season_id", flat=True))


# -- Case files / fabula ------------------------------------------------------------


class CaseFileListView(SearchableListView):
    """List with a season filter (TZ FR-CLA-001, 005)."""

    model = CaseFile
    template_name = "management/cases/case_list.html"
    context_object_name = "case_files"
    search_fields = ("title",)

    def get_queryset(self) -> QuerySet:
        queryset = super().get_queryset().select_related("season")
        season_id = self.request.GET.get("season", "").strip()
        if season_id:
            queryset = queryset.filter(season_id=season_id)
        return queryset

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["seasons"] = Season.objects.order_by("-year")
        context["selected_season"] = self.request.GET.get("season", "")
        context["final_published_season_ids"] = _final_published_season_ids()
        return context


class CaseFileCreateView(ManagementRoleMixin, CreateView):
    model = CaseFile
    form_class = CaseFileForm
    template_name = "management/cases/case_form.html"
    context_object_name = "case_file"
    success_url = reverse_lazy("cases_mgmt:list")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["final_published_season_ids"] = _final_published_season_ids()
        return context

    def form_valid(self, form: CaseFileForm):
        response = super().form_valid(form)
        messages.success(self.request, _("Case file saved as a draft — not published yet."))
        return response


class CaseFileUpdateView(ManagementRoleMixin, UpdateView):
    model = CaseFile
    form_class = CaseFileForm
    template_name = "management/cases/case_form.html"
    context_object_name = "case_file"
    success_url = reverse_lazy("cases_mgmt:list")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["final_published_season_ids"] = _final_published_season_ids(
            exclude_pk=self.object.pk
        )
        return context

    def form_valid(self, form: CaseFileForm):
        response = super().form_valid(form)
        messages.success(self.request, _("Case file updated."))
        return response


class CaseFilePublishView(ManagementRoleMixin, View):
    """Publish only if this version has not already been published (FR-CLA-001)."""

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        case_file = get_object_or_404(CaseFile, pk=pk)
        if case_file.published_at:
            messages.error(request, _("This case file version has already been published."))
        else:
            services.publish_case_file(case_file, actor=request.user, request=request)
            messages.success(request, _("Case file published; approved teams notified."))
        return redirect("cases_mgmt:list")


# -- Clarification questions ---------------------------------------------------------


class QuestionListView(ManagementRoleMixin, ListView):
    """Filter by ?status= and ?season= (TZ FR-CLA-002, 003)."""

    model = ClarificationQuestion
    template_name = "management/cases/questions_list.html"
    context_object_name = "questions"
    paginate_by = PAGE_SIZE

    def get_queryset(self) -> QuerySet:
        queryset = ClarificationQuestion.objects.select_related("team", "season").order_by(
            "-submitted_at"
        )
        status = self.request.GET.get("status", "").strip()
        if status:
            queryset = queryset.filter(status=status)
        season_id = self.request.GET.get("season", "").strip()
        if season_id:
            queryset = queryset.filter(season_id=season_id)
        return queryset

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["status_choices"] = QuestionStatus.choices
        context["seasons"] = Season.objects.order_by("-year")
        context["selected_status"] = self.request.GET.get("status", "")
        context["selected_season"] = self.request.GET.get("season", "")
        context["status_form"] = QuestionStatusForm()
        # Har qatorda faqat shu savol uchun mumkin bo'lgan holatlar ko'rsatiladi:
        # aks holda administrator imkonsiz variantni tanlab, xato oladi.
        for question in context[self.context_object_name]:
            question.next_status_choices = services.allowed_question_statuses(question.status)
        return context


def _questions_list_url(status: str, season: str) -> str:
    url = reverse("cases_mgmt:questions")
    params = {k: v for k, v in {"status": status, "season": season}.items() if v}
    return f"{url}?{urlencode(params)}" if params else url


class QuestionStatusView(ManagementRoleMixin, View):
    """Single-question status transition (FR-CLA-002); catches invalid transitions."""

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        question = get_object_or_404(ClarificationQuestion, pk=pk)
        redirect_url = _questions_list_url(
            request.POST.get("filter_status", ""), request.POST.get("filter_season", "")
        )
        form = QuestionStatusForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("Select a valid target status."))
            return redirect(redirect_url)
        try:
            services.set_question_status(
                question,
                form.cleaned_data["status"],
                actor=request.user,
                note=form.cleaned_data.get("note", ""),
                request=request,
            )
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Question status updated."))
        return redirect(redirect_url)


# -- Clarification batches (composer) -------------------------------------------------


class BatchListView(ManagementRoleMixin, ListView):
    model = ClarificationBatch
    template_name = "management/cases/batch_list.html"
    context_object_name = "batches"
    paginate_by = PAGE_SIZE

    def get_queryset(self) -> QuerySet:
        return ClarificationBatch.objects.select_related("season").order_by("-created_at")


class BatchCreateView(ManagementRoleMixin, CreateView):
    model = ClarificationBatch
    form_class = ClarificationBatchForm
    template_name = "management/cases/batch_form.html"
    context_object_name = "batch"

    def get_success_url(self) -> str:
        return reverse("cases_mgmt:batch-detail", kwargs={"pk": self.object.pk})

    def form_valid(self, form: ClarificationBatchForm):
        response = super().form_valid(form)
        messages.success(self.request, _("Draft clarification batch created."))
        return response


class BatchDetailView(ManagementRoleMixin, DetailView):
    """Composer: clarifications for this batch, add-clarification form, publish action."""

    model = ClarificationBatch
    template_name = "management/cases/batch_detail.html"
    context_object_name = "batch"

    def get_queryset(self) -> QuerySet:
        return ClarificationBatch.objects.select_related("season", "published_by")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        batch: ClarificationBatch = self.object
        context["clarifications"] = batch.clarifications.select_related("question__team")
        context["can_edit"] = batch.status == ClarificationBatch.Status.DRAFT
        context["clarification_form"] = ClarificationForm(season=batch.season)
        return context


class ClarificationAddView(ManagementRoleMixin, View):
    """Add a clarification to a draft batch; optionally links an ACCEPTED question."""

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        batch = get_object_or_404(ClarificationBatch, pk=pk)
        if batch.status != ClarificationBatch.Status.DRAFT:
            messages.error(
                request, _("This batch is already published and can no longer be edited.")
            )
            return redirect("cases_mgmt:batch-detail", pk=batch.pk)
        form = ClarificationForm(request.POST, season=batch.season)
        if not form.is_valid():
            messages.error(request, _("Could not add clarification — please check the form."))
            return redirect("cases_mgmt:batch-detail", pk=batch.pk)
        clarification = form.save(commit=False)
        clarification.season = batch.season
        clarification.batch = batch
        clarification.save()
        messages.success(request, _("Clarification added to the batch."))
        return redirect("cases_mgmt:batch-detail", pk=batch.pk)


class ClarificationRemoveView(ManagementRoleMixin, View):
    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        clarification = get_object_or_404(Clarification, pk=pk)
        batch = clarification.batch
        if batch is not None and batch.status != ClarificationBatch.Status.DRAFT:
            messages.error(
                request, _("This batch is already published and can no longer be edited.")
            )
            return redirect("cases_mgmt:batch-detail", pk=batch.pk)
        clarification.delete()
        messages.success(request, _("Clarification removed."))
        if batch is not None:
            return redirect("cases_mgmt:batch-detail", pk=batch.pk)
        return redirect("cases_mgmt:batches")


class BatchPublishView(ManagementRoleMixin, View):
    """Publish the whole batch atomically — ALL approved teams are notified at once
    (FR-CLA-004). The confirmation of that fact lives in the template (batch_detail.html);
    an empty batch is rejected by the service."""

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        batch = get_object_or_404(ClarificationBatch, pk=pk)
        try:
            services.publish_batch(batch, actor=request.user, request=request)
        except ValidationError as exc:
            messages.error(request, _error_text(exc))
        else:
            messages.success(request, _("Batch published; approved teams notified simultaneously."))
        return redirect("cases_mgmt:batch-detail", pk=batch.pk)

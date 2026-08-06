from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.accounts.models import Roles
from apps.common.permissions import RoleRequiredMixin
from apps.competitions.forms import SeasonDeadlineForm, SeasonForm
from apps.competitions.models import Season, SeasonDeadline
from apps.competitions.services import create_season_with_defaults

MANAGEMENT_ROLES = (Roles.ADMIN, Roles.SUPERADMIN)


class SeasonListView(RoleRequiredMixin, ListView):
    allowed_roles = MANAGEMENT_ROLES
    model = Season
    template_name = "management/seasons/list.html"
    context_object_name = "seasons"

    def get_queryset(self):
        return Season.objects.annotate(deadlines_count=Count("deadlines"))


class SeasonDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = MANAGEMENT_ROLES
    model = Season
    template_name = "management/seasons/detail.html"
    context_object_name = "season"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["deadlines"] = self.object.deadlines.all()
        context["scoring_config"] = getattr(self.object, "scoring_config", None)
        return context


class SeasonCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = MANAGEMENT_ROLES
    model = Season
    form_class = SeasonForm
    template_name = "management/seasons/form.html"

    def form_valid(self, form: SeasonForm):
        self.object = create_season_with_defaults(**form.cleaned_data)
        return redirect(self.get_success_url())

    def get_success_url(self) -> str:
        return reverse("competitions:season_detail", kwargs={"pk": self.object.pk})


class SeasonUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = MANAGEMENT_ROLES
    model = Season
    form_class = SeasonForm
    template_name = "management/seasons/form.html"

    def get_success_url(self) -> str:
        return reverse("competitions:season_detail", kwargs={"pk": self.object.pk})


class DeadlineCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = MANAGEMENT_ROLES
    model = SeasonDeadline
    form_class = SeasonDeadlineForm
    template_name = "management/seasons/deadline_form.html"
    context_object_name = "deadline"

    def dispatch(self, request, *args, **kwargs):
        self.season = get_object_or_404(Season, pk=kwargs["season_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["season"] = self.season
        return context

    def form_valid(self, form: SeasonDeadlineForm):
        form.instance.season = self.season
        return super().form_valid(form)

    def get_success_url(self) -> str:
        return reverse("competitions:season_detail", kwargs={"pk": self.season.pk})


class DeadlineUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = MANAGEMENT_ROLES
    model = SeasonDeadline
    form_class = SeasonDeadlineForm
    template_name = "management/seasons/deadline_form.html"
    context_object_name = "deadline"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["season"] = self.object.season
        return context

    def get_success_url(self) -> str:
        return reverse("competitions:season_detail", kwargs={"pk": self.object.season.pk})

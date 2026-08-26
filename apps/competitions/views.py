from django.contrib import messages
from django.db.models import Count
from django.http import HttpRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.accounts.models import Roles
from apps.common.permissions import RoleRequiredMixin
from apps.competitions.forms import SeasonDeadlineForm, SeasonForm
from apps.competitions.models import Season, SeasonDeadline
from apps.competitions.services import archive_season, create_season_with_defaults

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
        messages.success(self.request, _("Season created."))
        if self.object.is_current:
            # `Season.save()` boshqa mavsumlardan bayroqni oladi — bu jimgina
            # bo'lmasligi kerak, chunki butun sayt shu mavsumga qarab ishlaydi.
            messages.success(self.request, _("Season set as current."))
        return redirect(self.get_success_url())

    def form_invalid(self, form: SeasonForm):
        messages.error(
            self.request, _("Could not create the season. Please correct the errors below.")
        )
        return super().form_invalid(form)

    def get_success_url(self) -> str:
        return reverse("competitions:season_detail", kwargs={"pk": self.object.pk})


class ArchiveSeasonView(RoleRequiredMixin, View):
    """TZ §19, PLAN task 90: mavsumni arxivlash — POST only, natija read-only bo'ladi.

    Delegates the state change + audit logging to `services.archive_season`;
    this view only enforces the role check and redirects back to the detail
    page with a confirmation message (TZ §18.2 — permission always checked
    server-side).
    """

    allowed_roles = MANAGEMENT_ROLES

    def post(self, request: HttpRequest, pk) -> HttpResponseRedirect:
        season = get_object_or_404(Season, pk=pk)
        archive_season(season, actor=request.user, request=request)
        messages.success(
            request,
            _('Season "%(name)s" has been archived and is now read-only.') % {"name": season.name},
        )
        return redirect(reverse("competitions:season_detail", kwargs={"pk": season.pk}))


class SeasonUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = MANAGEMENT_ROLES
    model = Season
    form_class = SeasonForm
    template_name = "management/seasons/form.html"

    def form_valid(self, form: SeasonForm):
        response = super().form_valid(form)
        messages.success(self.request, _("Season updated."))
        if "is_current" in form.changed_data and self.object.is_current:
            messages.success(self.request, _("Season set as current."))
        return response

    def form_invalid(self, form: SeasonForm):
        messages.error(
            self.request, _("Could not save the season. Please correct the errors below.")
        )
        return super().form_invalid(form)

    def get_success_url(self) -> str:
        return reverse("competitions:season_detail", kwargs={"pk": self.object.pk})


class DeadlineCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = MANAGEMENT_ROLES
    model = SeasonDeadline
    form_class = SeasonDeadlineForm
    template_name = "management/seasons/deadline_form.html"
    context_object_name = "deadline"

    def dispatch(self, request, *args, **kwargs):
        # Ruxsat tekshiruvi obyektni izlashdan OLDIN — mavjudlik oshkor bo'lmasligi uchun
        user = request.user
        if not user.is_authenticated or not (user.is_superuser or user.role in MANAGEMENT_ROLES):
            return super().dispatch(request, *args, **kwargs)
        self.season = get_object_or_404(Season, pk=kwargs["season_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["season"] = self.season
        return context

    def form_valid(self, form: SeasonDeadlineForm):
        form.instance.season = self.season
        response = super().form_valid(form)
        messages.success(self.request, _("Deadline created."))
        return response

    def form_invalid(self, form: SeasonDeadlineForm):
        messages.error(
            self.request, _("Could not create the deadline. Please correct the errors below.")
        )
        return super().form_invalid(form)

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

    def form_valid(self, form: SeasonDeadlineForm):
        response = super().form_valid(form)
        messages.success(self.request, _("Deadline updated."))
        return response

    def form_invalid(self, form: SeasonDeadlineForm):
        messages.error(
            self.request, _("Could not save the deadline. Please correct the errors below.")
        )
        return super().form_invalid(form)

    def get_success_url(self) -> str:
        return reverse("competitions:season_detail", kwargs={"pk": self.object.season.pk})

import logging

from django.conf import settings
from django.http import Http404
from django.db import IntegrityError, transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.debug import sensitive_post_parameters
from django.core.paginator import Paginator
from django.db.models import Q, Count
from django.views.decorators.http import require_http_methods, require_safe
from django.views.decorators.cache import never_cache
from .forms import RegistrationForm, RegistrationStatusForm
from .models import Workshop, Registration

logger = logging.getLogger(__name__)


@require_safe
def home(request):
    query = request.GET.get("q", "").strip()
    availability = request.GET.get("availability", "all")
    if availability not in {"all", "open", "closed"}:
        availability = "all"
    pulse = Workshop.objects.aggregate(total=Count("pk"),
        open=Count("pk", filter=Q(registration_open=True)),
        closed=Count("pk", filter=Q(registration_open=False)))
    workshops = Workshop.objects.order_by("code")
    if availability != "all":
        workshops = workshops.filter(registration_open=availability == "open")
    if query:
        workshops = workshops.filter(
            Q(title__icontains=query) | Q(code__icontains=query))
    paginator = Paginator(workshops, 3)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(request, "myapp/home.html", {"page_obj": page_obj, "query": query, "pulse": pulse, "availability": availability})


@require_safe
def workshop_detail(request, pk):
    workshop = get_object_or_404(Workshop, pk=pk)
    return render(request, "myapp/workshop_detail.html", {"workshop": workshop})


@sensitive_post_parameters()
@never_cache
@require_http_methods(["GET", "POST"])
def register(request):
    closed_selection = False
    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            # Recheck availability inside the write transaction. SQLite remains
            # the classroom database; a future multi-user deployment needs load testing.
            try:
                with transaction.atomic():
                    workshop = Workshop.objects.select_for_update().filter(
                        pk=form.cleaned_data["workshop"].pk,
                        registration_open=True).first()
                    if workshop is None:
                        form.add_error("workshop", "Registration for this workshop is closed.")
                    else:
                        registration = form.save()
                        if settings.CONFIRMATION_SESSION_REQUIRED:
                            request.session['last_registration_id'] = registration.registration_id
                        return redirect("myapp:registration_success",
                                        registration_id=registration.registration_id)
            except IntegrityError:
                # The unique database constraint is authoritative even in a race.
                logger.warning('Registration could not be saved because of a database constraint.')
                form.add_error(None, 'Registration could not be saved. Please try again.')
    else:
        workshop_id = request.GET.get("workshop", "")
        form = RegistrationForm()
        if workshop_id.isascii() and workshop_id.isdigit() and len(workshop_id) <= 18:
            workshop = Workshop.objects.filter(pk=int(workshop_id), registration_open=True).first()
            if workshop:
                form = RegistrationForm(initial={"workshop": workshop.pk})
            elif Workshop.objects.filter(pk=int(workshop_id), registration_open=False).exists():
                closed_selection = True
    return render(request, "myapp/register.html", {"form": form, "closed_selection": closed_selection})


@never_cache
@require_safe
def registration_success(request, registration_id):
    if (settings.CONFIRMATION_SESSION_REQUIRED and
            request.session.get('last_registration_id') != registration_id):
        raise Http404('Registration confirmation not found.')
    registration = get_object_or_404(Registration.objects.select_related("workshop"), registration_id=registration_id)
    return render(request, "myapp/registration_success.html", {"registration": registration})


@sensitive_post_parameters()
@never_cache
@require_http_methods(["GET", "POST"])
def registration_status(request):
    registration = None
    if request.method == "POST":
        form = RegistrationStatusForm(request.POST)
        if form.is_valid():
            matches = Registration.objects.select_related("workshop").filter(
                registration_id=form.cleaned_data["registration_id"])
            if settings.STATUS_EMAIL_REQUIRED:
                matches = matches.filter(email__iexact=form.cleaned_data['email'])
            registration = matches.first()
            if registration is None:
                message = ('No registration found with these details.' if settings.STATUS_EMAIL_REQUIRED
                           else 'No registration found with this ID.')
                form.add_error("registration_id", message)
    else:
        form = RegistrationStatusForm()
    return render(request, "myapp/registration_status.html",
                  {"form": form, "registration": registration,
                   "email_required": settings.STATUS_EMAIL_REQUIRED})

"""Page views for EventFlow (SSR templates hydrated with live backend data)."""
import json
from datetime import datetime, timezone as dt_timezone

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import Http404, HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Category, Event, FavoriteEvent, Notification, Registration, Speaker, User, Venue
from .services import generate_qr_data_uri, log_security_event


def _platform_stats() -> dict:
    return {
        "total_events": Event.objects.exclude(status=Event.STATUS_DRAFT).count(),
        "registered_participants": Registration.objects.filter(
            status__in=[Registration.STATUS_CONFIRMED, Registration.STATUS_ATTENDED]
        ).count(),
        "active_organizers": User.objects.filter(role=User.ROLE_ORGANIZER, is_active=True).count(),
        "completed_events": Event.objects.filter(
            Q(status=Event.STATUS_COMPLETED) | Q(end_datetime__lt=timezone.now(), status=Event.STATUS_PUBLISHED)
        ).count(),
    }


def landing_view(request):
    now = timezone.now()
    featured_events = (
        Event.objects.filter(status=Event.STATUS_PUBLISHED, is_featured=True)
        .select_related("category", "organizer", "venue")
        .order_by("start_datetime")[:6]
    )
    if not featured_events:
        featured_events = (
            Event.objects.filter(status=Event.STATUS_PUBLISHED)
            .select_related("category", "organizer", "venue")
            .order_by("start_datetime")[:6]
        )
    upcoming_events = (
        Event.objects.filter(status=Event.STATUS_PUBLISHED, start_datetime__gte=now)
        .select_related("category", "organizer", "venue")
        .order_by("start_datetime")[:6]
    )
    categories = Category.objects.annotate(
        event_count=Count("events", filter=Q(events__status=Event.STATUS_PUBLISHED))
    ).order_by("-event_count", "name")[:8]

    favorite_ids = set()
    if request.user.is_authenticated:
        favorite_ids = set(
            FavoriteEvent.objects.filter(user=request.user).values_list("event_id", flat=True)
        )

    return render(
        request,
        "landing.html",
        {
            "stats": _platform_stats(),
            "featured_events": featured_events,
            "upcoming_events": upcoming_events,
            "categories": categories,
            "favorite_ids": favorite_ids,
        },
    )


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard_redirect")

    error = None
    next_url = request.GET.get("next") or request.POST.get("next") or ""
    if request.method == "POST":
        identifier = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=identifier, password=password)
        if user is None and "@" in identifier:
            matched = User.objects.filter(email__iexact=identifier).first()
            if matched:
                user = authenticate(request, username=matched.username, password=password)
        if user is not None:
            if not user.is_active:
                error = "This account has been suspended. Please contact an administrator."
            else:
                login(request, user)
                log_security_event(user, "user_login", user.username, "info", "Successful login", request)
                if next_url and next_url.startswith("/"):
                    return redirect(next_url)
                return redirect("dashboard_redirect")
        else:
            log_security_event(None, "failed_login", identifier, "warning", "Invalid credentials", request)
            error = "Invalid username/email or password. Please check your credentials and try again."

    return render(request, "login.html", {"error": error, "next_url": next_url})


def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard_redirect")

    errors = {}
    form_data = {}
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        first_name = request.POST.get("first_name", "").strip()
        last_name = request.POST.get("last_name", "").strip()
        organization = request.POST.get("organization", "").strip()
        role = request.POST.get("role", User.ROLE_PARTICIPANT)
        password = request.POST.get("password", "")
        confirm_password = request.POST.get("confirm_password", "")

        form_data = {
            "username": username,
            "email": email,
            "first_name": first_name,
            "last_name": last_name,
            "organization": organization,
            "role": role,
        }

        if role not in (User.ROLE_PARTICIPANT, User.ROLE_ORGANIZER):
            role = User.ROLE_PARTICIPANT
        if len(username) < 3:
            errors["username"] = "Username must be at least 3 characters."
        elif User.objects.filter(username__iexact=username).exists():
            errors["username"] = "That username is already taken."
        if not email or "@" not in email:
            errors["email"] = "Enter a valid email address."
        elif User.objects.filter(email__iexact=email).exists():
            errors["email"] = "An account with this email already exists."
        if len(password) < 8:
            errors["password"] = "Password must be at least 8 characters."
        if password != confirm_password:
            errors["confirm_password"] = "Passwords do not match."

        if not errors:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name,
                organization=organization,
                role=role,
                is_verified_organizer=(role == User.ROLE_ORGANIZER),
            )
            Notification.objects.create(
                recipient=user,
                category=Notification.CAT_SYSTEM,
                title="Welcome to EVENTFLOW",
                message="Your account is ready. Explore upcoming events or open your personalized workspace.",
                link="/events/",
            )
            log_security_event(user, "user_registered", user.username, "info", f"Role: {role}", request)
            login(request, user)
            return redirect("dashboard_redirect")

    return render(request, "register.html", {"errors": errors, "form_data": form_data})


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        log_security_event(request.user, "user_logout", request.user.username, "info", "", request)
    logout(request)
    return redirect("landing")


def event_discovery_view(request):
    categories = Category.objects.all()
    venues = Venue.objects.filter(is_active=True)
    return render(
        request,
        "events/discovery.html",
        {
            "categories": categories,
            "venues": venues,
            "initial_query": request.GET.get("q", ""),
            "initial_category": request.GET.get("category", ""),
        },
    )


def event_details_view(request, slug):
    event = get_object_or_404(
        Event.objects.select_related("category", "organizer", "venue").prefetch_related("speakers"),
        slug=slug,
    )
    if event.status == Event.STATUS_DRAFT and (
        not request.user.is_authenticated or (request.user != event.organizer and not request.user.is_admin_role)
    ):
        raise Http404("Event not found")

    is_favorited = False
    user_registration = None
    if request.user.is_authenticated:
        is_favorited = FavoriteEvent.objects.filter(user=request.user, event=event).exists()
        user_registration = (
            Registration.objects.filter(event=event, participant=request.user)
            .exclude(status=Registration.STATUS_CANCELLED)
            .first()
        )

    related_events = (
        Event.objects.filter(status=Event.STATUS_PUBLISHED, category=event.category)
        .exclude(pk=event.pk)
        .select_related("category", "organizer", "venue")[:3]
    )
    announcements = event.announcements.select_related("author")[:5]

    return render(
        request,
        "events/details.html",
        {
            "event": event,
            "is_favorited": is_favorited,
            "user_registration": user_registration,
            "related_events": related_events,
            "announcements": announcements,
        },
    )


@login_required
def event_create_view(request):
    if not (request.user.is_organizer_role or request.user.is_admin_role):
        return HttpResponseForbidden("Only organizers or administrators can create events.")
    categories = Category.objects.all()
    venues = Venue.objects.filter(is_active=True)
    speakers = Speaker.objects.all()
    edit_event = None
    edit_id = request.GET.get("edit")
    if edit_id and str(edit_id).isdigit():
        candidate = get_object_or_404(Event, pk=int(edit_id))
        if request.user.is_admin_role or candidate.organizer_id == request.user.id:
            edit_event = candidate
    return render(
        request,
        "events/create.html",
        {
            "categories": categories,
            "venues": venues,
            "speakers": speakers,
            "edit_event": edit_event,
        },
    )


@login_required
def dashboard_redirect_view(request):
    if request.user.is_admin_role:
        return redirect("admin_dashboard")
    if request.user.is_organizer_role:
        return redirect("organizer_dashboard")
    return redirect("participant_dashboard")


@login_required
def admin_dashboard_view(request):
    if not request.user.is_admin_role:
        return HttpResponseForbidden("Administrator access required.")
    return render(
        request,
        "dashboards/admin.html",
        {
            "categories": Category.objects.all(),
            "venues": Venue.objects.all(),
        },
    )


@login_required
def organizer_dashboard_view(request):
    if not (request.user.is_organizer_role or request.user.is_admin_role):
        return HttpResponseForbidden("Organizer access required.")
    return render(
        request,
        "dashboards/organizer.html",
        {
            "categories": Category.objects.all(),
            "venues": Venue.objects.filter(is_active=True),
            "speakers": Speaker.objects.all(),
            "my_events": Event.objects.filter(organizer=request.user).order_by("-start_datetime"),
        },
    )


@login_required
def participant_dashboard_view(request):
    return render(
        request,
        "dashboards/participant.html",
        {
            "categories": Category.objects.all(),
        },
    )


@login_required
def scheduling_calendar_view(request):
    return render(
        request,
        "scheduling/calendar.html",
        {
            "categories": Category.objects.all(),
            "venues": Venue.objects.filter(is_active=True),
            "speakers": Speaker.objects.all(),
            "can_edit_schedule": request.user.is_admin_role or request.user.is_organizer_role,
        },
    )


@login_required
def analytics_reports_view(request):
    if not (request.user.is_organizer_role or request.user.is_admin_role):
        return HttpResponseForbidden("Organizer or Administrator access required.")
    return render(request, "analytics/reports.html")


@login_required
def ticket_view(request, registration_code):
    reg = get_object_or_404(
        Registration.objects.select_related("event", "event__category", "event__venue", "event__organizer", "participant"),
        registration_code=registration_code,
    )
    if (
        reg.participant_id != request.user.id
        and reg.event.organizer_id != request.user.id
        and not request.user.is_admin_role
    ):
        return HttpResponseForbidden("You do not have access to this ticket.")

    qr_payload = f"EVENTFLOW|{reg.registration_code}|{reg.qr_token}"
    qr_data_uri = generate_qr_data_uri(qr_payload)
    return render(
        request,
        "tickets/ticket.html",
        {
            "registration": reg,
            "event": reg.event,
            "qr_data_uri": qr_data_uri,
            "qr_payload": qr_payload,
        },
    )


@login_required
def ticket_ics_view(request, registration_code):
    reg = get_object_or_404(Registration.objects.select_related("event", "event__venue"), registration_code=registration_code)
    if (
        reg.participant_id != request.user.id
        and reg.event.organizer_id != request.user.id
        and not request.user.is_admin_role
    ):
        return HttpResponseForbidden("You do not have access to this ticket.")

    ev = reg.event
    dt_fmt = "%Y%m%dT%H%M%SZ"
    start_str = ev.start_datetime.astimezone(dt_timezone.utc).strftime(dt_fmt)
    end_str = ev.end_datetime.astimezone(dt_timezone.utc).strftime(dt_fmt)
    stamp_str = datetime.now(dt_timezone.utc).strftime(dt_fmt)
    summary_clean = ev.title.replace("\n", " ")
    location_clean = ev.location_label.replace("\n", " ")
    ics_content = "\r\n".join(
        [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//EVENTFLOW//Digital Event Platform//EN",
            "BEGIN:VEVENT",
            f"UID:{reg.registration_code}@eventflow.app",
            f"DTSTAMP:{stamp_str}",
            f"DTSTART:{start_str}",
            f"DTEND:{end_str}",
            f"SUMMARY:{summary_clean}",
            f"LOCATION:{location_clean}",
            f"DESCRIPTION:Ticket {reg.registration_code} - {ev.summary or ev.title}",
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        ]
    )
    response = HttpResponse(ics_content, content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{reg.registration_code}.ics"'
    return response

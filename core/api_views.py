"""JSON API endpoints for EventFlow with strict backend validation and role enforcement."""
import csv
import io
import json
from datetime import timedelta

import openpyxl
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_GET, require_POST

from .models import (
    Announcement,
    Category,
    Event,
    FavoriteEvent,
    Notification,
    Registration,
    SecurityLog,
    Speaker,
    User,
    Venue,
)
from .services import (
    broadcast_event_update,
    cancel_registration,
    check_scheduling_conflicts,
    create_and_push_notification,
    log_security_event,
    register_participant_for_event,
    serialize_event_summary,
)


def _json_body(request) -> dict:
    if not request.body:
        return {}
    try:
        return json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {}


def _parse_iso_dt(value: str):
    if not value:
        return None
    dt = parse_datetime(value)
    if dt is None:
        return None
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.get_current_timezone())
    return dt


@require_GET
def api_bootstrap(request):
    """Initial application bootstrap payload for the branded loader."""
    user_payload = None
    unread = 0
    if request.user.is_authenticated:
        unread = request.user.notifications.filter(is_read=False, is_archived=False).count()
        user_payload = {
            "id": request.user.id,
            "username": request.user.username,
            "display_name": request.user.display_name,
            "role": request.user.role,
            "theme": request.user.theme_preference,
        }
    return JsonResponse(
        {
            "ok": True,
            "user": user_payload,
            "unread_notifications": unread,
            "stats": {
                "total_events": Event.objects.exclude(status=Event.STATUS_DRAFT).count(),
                "registered_participants": Registration.objects.filter(
                    status__in=[Registration.STATUS_CONFIRMED, Registration.STATUS_ATTENDED]
                ).count(),
                "active_organizers": User.objects.filter(role=User.ROLE_ORGANIZER, is_active=True).count(),
                "completed_events": Event.objects.filter(
                    Q(status=Event.STATUS_COMPLETED) | Q(end_datetime__lt=timezone.now(), status=Event.STATUS_PUBLISHED)
                ).count(),
            },
        }
    )


@require_GET
def api_platform_stats(request):
    return JsonResponse(
        {
            "total_events": Event.objects.exclude(status=Event.STATUS_DRAFT).count(),
            "registered_participants": Registration.objects.filter(
                status__in=[Registration.STATUS_CONFIRMED, Registration.STATUS_ATTENDED]
            ).count(),
            "active_organizers": User.objects.filter(role=User.ROLE_ORGANIZER, is_active=True).count(),
            "completed_events": Event.objects.filter(
                Q(status=Event.STATUS_COMPLETED) | Q(end_datetime__lt=timezone.now(), status=Event.STATUS_PUBLISHED)
            ).count(),
        }
    )


@require_GET
def api_events_list(request):
    """Search, filter, sort, and paginate events."""
    qs = Event.objects.select_related("category", "organizer", "venue").annotate(
        _confirmed_count=Count(
            "registrations",
            filter=Q(registrations__status__in=[Registration.STATUS_CONFIRMED, Registration.STATUS_ATTENDED]),
            distinct=True,
        ),
        _waitlisted_count=Count(
            "registrations",
            filter=Q(registrations__status=Registration.STATUS_WAITLISTED),
            distinct=True,
        ),
    )

    # Visibility filtering: non-admin/non-owner sees published & completed
    status_param = request.GET.get("status", "").strip()
    if status_param and status_param != "all":
        if status_param == Event.STATUS_DRAFT and not (
            request.user.is_authenticated and (request.user.is_admin_role or request.user.is_organizer_role)
        ):
            qs = qs.filter(status=Event.STATUS_PUBLISHED)
        else:
            qs = qs.filter(status=status_param)
    else:
        qs = qs.filter(status__in=[Event.STATUS_PUBLISHED, Event.STATUS_COMPLETED])

    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(
            Q(title__icontains=q)
            | Q(summary__icontains=q)
            | Q(description__icontains=q)
            | Q(category__name__icontains=q)
            | Q(venue__name__icontains=q)
            | Q(venue__city__icontains=q)
            | Q(organizer__first_name__icontains=q)
            | Q(organizer__last_name__icontains=q)
            | Q(organizer__organization__icontains=q)
        )

    if request.GET.get("suggest") == "1":
        suggestions = [
            {
                "title": ev.title,
                "slug": ev.slug,
                "category": ev.category.name,
                "location": ev.location_label,
            }
            for ev in qs[:6]
        ]
        return JsonResponse({"suggestions": suggestions})

    category = request.GET.get("category", "").strip()
    if category and category != "all":
        qs = qs.filter(Q(category__slug=category) | Q(category__id=category if category.isdigit() else -1))

    location = request.GET.get("location", "").strip()
    if location:
        qs = qs.filter(Q(venue__city__icontains=location) | Q(venue__name__icontains=location))

    mode = request.GET.get("mode", "").strip()
    if mode == "online":
        qs = qs.filter(is_online=True)
    elif mode == "offline":
        qs = qs.filter(is_online=False)

    price_type = request.GET.get("price_type", "").strip()
    if price_type == "free":
        qs = qs.filter(is_free=True)
    elif price_type == "paid":
        qs = qs.filter(is_free=False)

    date_from = request.GET.get("date_from", "").strip()
    if date_from:
        qs = qs.filter(start_datetime__date__gte=date_from)
    date_to = request.GET.get("date_to", "").strip()
    if date_to:
        qs = qs.filter(start_datetime__date__lte=date_to)

    if request.GET.get("available_only") == "1":
        # Filter after annotation or via python-safe filter; capacity > _confirmed_count
        from django.db.models import F

        qs = qs.filter(capacity__gt=F("_confirmed_count"))

    sort = request.GET.get("sort", "soonest")
    if sort == "popular":
        qs = qs.order_by("-_confirmed_count", "start_datetime")
    elif sort == "newest":
        qs = qs.order_by("-created_at")
    elif sort == "title":
        qs = qs.order_by("title")
    else:
        qs = qs.order_by("start_datetime")

    page_num = int(request.GET.get("page", 1) or 1)
    page_size = min(24, max(1, int(request.GET.get("page_size", 9) or 9)))
    paginator = Paginator(qs, page_size)
    page_obj = paginator.get_page(page_num)

    items = [serialize_event_summary(ev, request.user) for ev in page_obj.object_list]
    return JsonResponse(
        {
            "events": items,
            "pagination": {
                "page": page_obj.number,
                "num_pages": paginator.num_pages,
                "total": paginator.count,
                "has_next": page_obj.has_next(),
                "has_previous": page_obj.has_previous(),
            },
        }
    )


@login_required
@require_POST
def api_event_create(request):
    if not (request.user.is_organizer_role or request.user.is_admin_role):
        return JsonResponse({"error": "Only organizers or administrators can create events."}, status=403)

    data = _json_body(request)
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    summary = (data.get("summary") or "").strip()
    category_id = data.get("category_id")
    venue_id = data.get("venue_id") or None
    is_online = bool(data.get("is_online", False))
    online_url = (data.get("online_url") or "").strip()
    start_dt = _parse_iso_dt(data.get("start_datetime", ""))
    end_dt = _parse_iso_dt(data.get("end_datetime", ""))
    deadline_dt = _parse_iso_dt(data.get("registration_deadline", "")) or start_dt
    speaker_ids = data.get("speaker_ids") or []

    errors = {}
    if len(title) < 4:
        errors["title"] = "Event title must be at least 4 characters."
    if len(description) < 10:
        errors["description"] = "Please provide a detailed description (10+ characters)."
    if not category_id or not Category.objects.filter(pk=category_id).exists():
        errors["category_id"] = "Select a valid category."
    if not start_dt or not end_dt:
        errors["start_datetime"] = "Provide valid start and end date/times."
    elif end_dt <= start_dt:
        errors["end_datetime"] = "End time must be after start time."
    if not is_online and not venue_id:
        errors["venue_id"] = "Select a venue or mark the event as online."

    try:
        capacity = int(data.get("capacity", 100))
        if capacity < 1 or capacity > 50000:
            errors["capacity"] = "Capacity must be between 1 and 50,000."
    except (TypeError, ValueError):
        errors["capacity"] = "Invalid capacity."
        capacity = 100

    is_free = bool(data.get("is_free", True))
    try:
        price = 0 if is_free else float(data.get("price", 0))
        if price < 0:
            errors["price"] = "Price cannot be negative."
    except (TypeError, ValueError):
        errors["price"] = "Invalid price."
        price = 0

    if errors:
        return JsonResponse({"error": "Validation failed.", "errors": errors}, status=400)

    # Server-side scheduling conflict validation
    conflict_result = check_scheduling_conflicts(
        start_dt=start_dt,
        end_dt=end_dt,
        organizer_id=request.user.id,
        venue_id=int(venue_id) if venue_id else None,
        is_online=is_online,
        speaker_ids=speaker_ids,
    )
    if conflict_result["has_conflict"]:
        return JsonResponse(
            {
                "error": "Scheduling conflict detected.",
                "conflict": True,
                "conflicts": conflict_result["conflicts"],
                "alternatives": conflict_result["alternatives"],
            },
            status=409,
        )

    requested_status = data.get("status", Event.STATUS_PUBLISHED)
    if requested_status not in (Event.STATUS_DRAFT, Event.STATUS_PUBLISHED, Event.STATUS_PENDING):
        requested_status = Event.STATUS_PUBLISHED

    ev = Event.objects.create(
        title=title,
        summary=summary[:280],
        description=description,
        category_id=int(category_id),
        organizer=request.user,
        venue_id=int(venue_id) if (venue_id and not is_online) else None,
        start_datetime=start_dt,
        end_datetime=end_dt,
        registration_deadline=deadline_dt,
        capacity=capacity,
        is_free=is_free,
        price=price,
        is_online=is_online,
        online_url=online_url,
        status=requested_status,
        banner_theme=data.get("banner_theme", "aurora"),
        eligibility_requirements=(data.get("eligibility_requirements") or "").strip(),
        rules=(data.get("rules") or "").strip(),
        schedule_items=data.get("schedule_items") or [],
        contact_email=(data.get("contact_email") or request.user.email or "").strip(),
        is_featured=bool(data.get("is_featured", False) and request.user.is_admin_role),
    )
    if speaker_ids:
        valid_speakers = Speaker.objects.filter(id__in=[s for s in speaker_ids if str(s).isdigit()])
        ev.speakers.set(valid_speakers)

    log_security_event(request.user, "event_created", ev.title, "info", f"Status: {ev.status}", request)
    broadcast_event_update(ev, reason="event_created")

    return JsonResponse({"ok": True, "event": serialize_event_summary(ev, request.user)}, status=201)


@login_required
@require_POST
def api_event_update(request, event_id):
    ev = get_object_or_404(Event, pk=event_id)
    if not (request.user.is_admin_role or ev.organizer_id == request.user.id):
        return JsonResponse({"error": "Permission denied."}, status=403)

    data = _json_body(request)
    start_dt = _parse_iso_dt(data.get("start_datetime", "")) or ev.start_datetime
    end_dt = _parse_iso_dt(data.get("end_datetime", "")) or ev.end_datetime
    is_online = bool(data.get("is_online", ev.is_online))
    venue_id = data.get("venue_id", ev.venue_id)
    speaker_ids = data.get("speaker_ids", list(ev.speakers.values_list("id", flat=True)))

    conflict_result = check_scheduling_conflicts(
        start_dt=start_dt,
        end_dt=end_dt,
        organizer_id=ev.organizer_id,
        venue_id=int(venue_id) if (venue_id and not is_online) else None,
        is_online=is_online,
        speaker_ids=speaker_ids,
        exclude_event_id=ev.id,
    )
    if conflict_result["has_conflict"]:
        return JsonResponse(
            {
                "error": "Scheduling conflict detected.",
                "conflict": True,
                "conflicts": conflict_result["conflicts"],
                "alternatives": conflict_result["alternatives"],
            },
            status=409,
        )

    schedule_changed = (start_dt != ev.start_datetime) or (end_dt != ev.end_datetime)
    if "title" in data and len(data["title"].strip()) >= 4:
        ev.title = data["title"].strip()
    if "summary" in data:
        ev.summary = data["summary"].strip()[:280]
    if "description" in data and len(data["description"].strip()) >= 10:
        ev.description = data["description"].strip()
    if "category_id" in data and Category.objects.filter(pk=data["category_id"]).exists():
        ev.category_id = int(data["category_id"])
    if "capacity" in data:
        cap = int(data["capacity"])
        if cap >= ev.confirmed_count:
            ev.capacity = cap
        else:
            return JsonResponse(
                {"error": f"Capacity cannot be lower than current confirmed registrations ({ev.confirmed_count})."},
                status=400,
            )
    if "status" in data and data["status"] in dict(Event.STATUS_CHOICES):
        ev.status = data["status"]
    if "banner_theme" in data:
        ev.banner_theme = data["banner_theme"]
    if "eligibility_requirements" in data:
        ev.eligibility_requirements = data["eligibility_requirements"]
    if "rules" in data:
        ev.rules = data["rules"]
    if "schedule_items" in data and isinstance(data["schedule_items"], list):
        ev.schedule_items = data["schedule_items"]

    ev.is_online = is_online
    ev.venue_id = int(venue_id) if (venue_id and not is_online) else None
    ev.start_datetime = start_dt
    ev.end_datetime = end_dt
    ev.save()

    if "speaker_ids" in data:
        valid_speakers = Speaker.objects.filter(id__in=[s for s in speaker_ids if str(s).isdigit()])
        ev.speakers.set(valid_speakers)

    if schedule_changed:
        for reg in ev.registrations.filter(
            status__in=[Registration.STATUS_CONFIRMED, Registration.STATUS_WAITLISTED]
        ).select_related("participant"):
            create_and_push_notification(
                recipient=reg.participant,
                category=Notification.CAT_SCHEDULE,
                title=f"Schedule Updated: {ev.title}",
                message=f"New time: {ev.start_datetime.strftime('%b %d, %Y %I:%M %p UTC')}.",
                link=f"/events/{ev.slug}/",
            )

    broadcast_event_update(ev, reason="event_updated")
    log_security_event(request.user, "event_updated", ev.title, "info", "", request)
    return JsonResponse({"ok": True, "event": serialize_event_summary(ev, request.user)})


@login_required
@require_POST
def api_event_delete(request, event_id):
    ev = get_object_or_404(Event, pk=event_id)
    if not (request.user.is_admin_role or ev.organizer_id == request.user.id):
        return JsonResponse({"error": "Permission denied."}, status=403)

    data = _json_body(request)
    mode = data.get("mode", "cancel")
    title = ev.title

    if mode == "delete" and (request.user.is_admin_role or ev.confirmed_count == 0):
        ev.delete()
        log_security_event(request.user, "event_deleted", title, "warning", "", request)
        return JsonResponse({"ok": True, "deleted": True})

    ev.status = Event.STATUS_CANCELLED
    ev.save(update_fields=["status", "updated_at"])
    for reg in ev.registrations.filter(
        status__in=[Registration.STATUS_CONFIRMED, Registration.STATUS_WAITLISTED]
    ).select_related("participant"):
        create_and_push_notification(
            recipient=reg.participant,
            category=Notification.CAT_CANCELLATION,
            title=f"Event Cancelled: {ev.title}",
            message="The organizer has cancelled this event.",
            link="/events/",
        )
    broadcast_event_update(ev, reason="event_cancelled")
    log_security_event(request.user, "event_cancelled", title, "warning", "", request)
    return JsonResponse({"ok": True, "cancelled": True})


@login_required
@require_POST
def api_toggle_favorite(request, event_id):
    ev = get_object_or_404(Event, pk=event_id)
    fav, created = FavoriteEvent.objects.get_or_create(user=request.user, event=ev)
    if not created:
        fav.delete()
        return JsonResponse({"ok": True, "favorited": False})
    return JsonResponse({"ok": True, "favorited": True})


@login_required
@require_POST
def api_event_register(request, event_id):
    data = _json_body(request)
    full_name = data.get("full_name", request.user.display_name)
    email = data.get("email", request.user.email)
    phone = data.get("phone", request.user.phone)
    organization = data.get("organization", request.user.organization)
    notes = data.get("notes", "")
    eligibility_confirmed = bool(data.get("eligibility_confirmed", False))
    allow_waitlist = bool(data.get("allow_waitlist", True))

    if not full_name or not email:
        return JsonResponse({"error": "Full name and email are required."}, status=400)

    reg, err = register_participant_for_event(
        event_id=event_id,
        user=request.user,
        full_name=full_name,
        email=email,
        phone=phone,
        organization=organization,
        notes=notes,
        eligibility_confirmed=eligibility_confirmed,
        allow_waitlist=allow_waitlist,
    )
    if err:
        return JsonResponse({"error": err}, status=400)

    return JsonResponse(
        {
            "ok": True,
            "registration": {
                "id": reg.id,
                "code": reg.registration_code,
                "status": reg.status,
                "waitlist_position": reg.waitlist_position,
                "ticket_url": f"/tickets/{reg.registration_code}/",
                "ics_url": f"/tickets/{reg.registration_code}/ics/",
                "event": serialize_event_summary(reg.event, request.user),
            },
        },
        status=201,
    )


@login_required
@require_POST
def api_registration_cancel(request, reg_id):
    reg = get_object_or_404(Registration.objects.select_related("event"), pk=reg_id)
    if not (
        request.user.is_admin_role
        or reg.participant_id == request.user.id
        or reg.event.organizer_id == request.user.id
    ):
        return JsonResponse({"error": "Permission denied."}, status=403)

    ok, message = cancel_registration(reg, request.user)
    if not ok:
        return JsonResponse({"error": message}, status=400)
    return JsonResponse({"ok": True, "message": message})


@login_required
@require_POST
def api_registration_checkin(request):
    if not (request.user.is_organizer_role or request.user.is_admin_role):
        return JsonResponse({"error": "Organizer or Administrator access required."}, status=403)

    data = _json_body(request)
    code_or_payload = (data.get("code") or "").strip()
    if code_or_payload.startswith("EVENTFLOW|"):
        parts = code_or_payload.split("|")
        code_or_payload = parts[1] if len(parts) > 1 else code_or_payload

    reg = Registration.objects.select_related("event", "participant").filter(
        Q(registration_code__iexact=code_or_payload) | Q(qr_token__iexact=code_or_payload)
    ).first()
    if not reg:
        return JsonResponse({"error": f"No registration found matching '{code_or_payload}'."}, status=404)

    if not request.user.is_admin_role and reg.event.organizer_id != request.user.id:
        return JsonResponse({"error": "You can only check in participants for your own events."}, status=403)

    if reg.status == Registration.STATUS_CANCELLED:
        return JsonResponse({"error": "Cannot check in a cancelled registration."}, status=400)
    if reg.status == Registration.STATUS_WAITLISTED:
        return JsonResponse({"error": "Participant is on the waitlist and not yet confirmed."}, status=400)
    if reg.status == Registration.STATUS_ATTENDED:
        return JsonResponse(
            {
                "ok": True,
                "already_checked_in": True,
                "message": f"{reg.full_name} was already checked in.",
                "registration": {
                    "code": reg.registration_code,
                    "full_name": reg.full_name,
                    "event_title": reg.event.title,
                    "checked_in_at": reg.checked_in_at.isoformat() if reg.checked_in_at else None,
                },
            }
        )

    reg.status = Registration.STATUS_ATTENDED
    reg.checked_in_at = timezone.now()
    reg.save(update_fields=["status", "checked_in_at", "updated_at"])

    broadcast_event_update(reg.event, reason="attendance_checkin")
    return JsonResponse(
        {
            "ok": True,
            "message": f"Checked in {reg.full_name} ({reg.registration_code}).",
            "registration": {
                "code": reg.registration_code,
                "full_name": reg.full_name,
                "event_title": reg.event.title,
                "checked_in_at": reg.checked_in_at.isoformat(),
            },
        }
    )


@login_required
@require_GET
def api_calendar_events(request):
    """FullCalendar JSON feed scoped by user role and filters."""
    scope = request.GET.get("scope", "all")
    category = request.GET.get("category", "")
    venue = request.GET.get("venue", "")
    q = request.GET.get("q", "").strip()

    qs = Event.objects.exclude(status=Event.STATUS_CANCELLED).select_related("category", "venue", "organizer")

    if scope == "mine":
        if request.user.is_organizer_role:
            qs = qs.filter(organizer=request.user)
        else:
            qs = qs.filter(
                registrations__participant=request.user,
                registrations__status__in=[Registration.STATUS_CONFIRMED, Registration.STATUS_ATTENDED, Registration.STATUS_WAITLISTED],
            ).distinct()
    elif request.user.is_participant_role:
        qs = qs.filter(status__in=[Event.STATUS_PUBLISHED, Event.STATUS_COMPLETED])

    if category and category != "all":
        qs = qs.filter(category__slug=category)
    if venue and venue.isdigit():
        qs = qs.filter(venue_id=int(venue))
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(venue__name__icontains=q) | Q(category__name__icontains=q))

    events_json = []
    for ev in qs:
        can_drag = request.user.is_admin_role or (request.user.is_organizer_role and ev.organizer_id == request.user.id)
        events_json.append(
            {
                "id": str(ev.id),
                "title": ev.title,
                "start": ev.start_datetime.isoformat(),
                "end": ev.end_datetime.isoformat(),
                "backgroundColor": ev.category.color,
                "borderColor": ev.category.color,
                "editable": can_drag,
                "extendedProps": {
                    "slug": ev.slug,
                    "category": ev.category.name,
                    "location": ev.location_label,
                    "venue_id": ev.venue_id,
                    "organizer": ev.organizer.display_name,
                    "status": ev.status,
                    "confirmed": ev.confirmed_count,
                    "capacity": ev.capacity,
                    "is_online": ev.is_online,
                    "can_edit": can_drag,
                    "url": f"/events/{ev.slug}/",
                },
            }
        )
    return JsonResponse({"events": events_json})


@login_required
@require_POST
def api_calendar_check_conflicts(request):
    if not (request.user.is_organizer_role or request.user.is_admin_role):
        return JsonResponse({"error": "Permission denied."}, status=403)
    data = _json_body(request)
    start_dt = _parse_iso_dt(data.get("start_datetime", ""))
    end_dt = _parse_iso_dt(data.get("end_datetime", ""))
    if not start_dt or not end_dt:
        return JsonResponse({"error": "Invalid start or end datetime."}, status=400)

    exclude_id = data.get("exclude_event_id")
    organizer_id = request.user.id
    if exclude_id and str(exclude_id).isdigit():
        ev = Event.objects.filter(pk=int(exclude_id)).first()
        if ev:
            organizer_id = ev.organizer_id

    result = check_scheduling_conflicts(
        start_dt=start_dt,
        end_dt=end_dt,
        organizer_id=organizer_id,
        venue_id=int(data["venue_id"]) if data.get("venue_id") else None,
        is_online=bool(data.get("is_online", False)),
        speaker_ids=data.get("speaker_ids") or [],
        exclude_event_id=int(exclude_id) if (exclude_id and str(exclude_id).isdigit()) else None,
    )
    return JsonResponse(result)


@login_required
@require_POST
def api_calendar_reschedule(request):
    data = _json_body(request)
    event_id = data.get("event_id")
    ev = get_object_or_404(Event, pk=event_id)
    if not (request.user.is_admin_role or ev.organizer_id == request.user.id):
        return JsonResponse({"error": "You are not authorized to reschedule this event."}, status=403)

    start_dt = _parse_iso_dt(data.get("start_datetime", ""))
    end_dt = _parse_iso_dt(data.get("end_datetime", ""))
    if not start_dt or not end_dt:
        return JsonResponse({"error": "Invalid start or end datetime."}, status=400)

    venue_id = data.get("venue_id", ev.venue_id)
    conflict_result = check_scheduling_conflicts(
        start_dt=start_dt,
        end_dt=end_dt,
        organizer_id=ev.organizer_id,
        venue_id=int(venue_id) if (venue_id and not ev.is_online) else None,
        is_online=ev.is_online,
        speaker_ids=list(ev.speakers.values_list("id", flat=True)),
        exclude_event_id=ev.id,
    )
    if conflict_result["has_conflict"]:
        return JsonResponse(
            {
                "error": "Rescheduling blocked due to resource conflict.",
                "conflict": True,
                "conflicts": conflict_result["conflicts"],
                "alternatives": conflict_result["alternatives"],
            },
            status=409,
        )

    ev.start_datetime = start_dt
    ev.end_datetime = end_dt
    if venue_id and not ev.is_online:
        ev.venue_id = int(venue_id)
    ev.save(update_fields=["start_datetime", "end_datetime", "venue", "updated_at"])

    for reg in ev.registrations.filter(
        status__in=[Registration.STATUS_CONFIRMED, Registration.STATUS_WAITLISTED]
    ).select_related("participant"):
        create_and_push_notification(
            recipient=reg.participant,
            category=Notification.CAT_SCHEDULE,
            title=f"Event Rescheduled: {ev.title}",
            message=f"Moved to {ev.start_datetime.strftime('%b %d, %Y · %I:%M %p UTC')}.",
            link=f"/events/{ev.slug}/",
        )

    broadcast_event_update(ev, reason="event_rescheduled")
    log_security_event(request.user, "event_rescheduled", ev.title, "info", f"Start: {ev.start_datetime}", request)
    return JsonResponse({"ok": True, "event": serialize_event_summary(ev, request.user)})


@login_required
@require_GET
def api_admin_dashboard_data(request):
    if not request.user.is_admin_role:
        return JsonResponse({"error": "Administrator access required."}, status=403)

    range_param = request.GET.get("range", "30d")
    days = {"7d": 7, "30d": 30, "90d": 90, "1y": 365}.get(range_param, 30)
    since = timezone.now() - timedelta(days=days)

    total_users = User.objects.count()
    total_organizers = User.objects.filter(role=User.ROLE_ORGANIZER).count()
    total_events = Event.objects.count()
    active_events = Event.objects.filter(status=Event.STATUS_PUBLISHED, end_datetime__gte=timezone.now()).count()
    total_registrations = Registration.objects.exclude(status=Registration.STATUS_CANCELLED).count()
    total_attendance = Registration.objects.filter(status=Registration.STATUS_ATTENDED).count()
    pending_approvals = Event.objects.filter(status=Event.STATUS_PENDING).count() + User.objects.filter(
        role=User.ROLE_ORGANIZER, is_verified_organizer=False
    ).count()
    cancelled_events = Event.objects.filter(status=Event.STATUS_CANCELLED).count()

    # Chart A: User Growth
    growth_labels = []
    growth_values = []
    buckets = min(days, 12)
    step = max(1, days // buckets)
    for i in range(buckets - 1, -1, -1):
        bucket_end = timezone.now() - timedelta(days=i * step)
        bucket_start = bucket_end - timedelta(days=step)
        count = User.objects.filter(date_joined__gte=bucket_start, date_joined__lt=bucket_end).count()
        growth_labels.append(bucket_end.strftime("%b %d"))
        growth_values.append(count)

    # Chart B: Event Distribution by Category
    cat_dist = list(
        Category.objects.annotate(c=Count("events")).values("name", "c", "color").order_by("-c")
    )

    # Chart C: Registration Analytics
    reg_stats = {
        "confirmed": Registration.objects.filter(status=Registration.STATUS_CONFIRMED).count(),
        "attended": Registration.objects.filter(status=Registration.STATUS_ATTENDED).count(),
        "waitlisted": Registration.objects.filter(status=Registration.STATUS_WAITLISTED).count(),
        "cancelled": Registration.objects.filter(status=Registration.STATUS_CANCELLED).count(),
    }

    # Chart D: Attendance Analytics across top events
    top_events = Event.objects.annotate(
        reg_c=Count("registrations", filter=Q(registrations__status__in=[Registration.STATUS_CONFIRMED, Registration.STATUS_ATTENDED]), distinct=True),
        att_c=Count("registrations", filter=Q(registrations__status=Registration.STATUS_ATTENDED), distinct=True),
    ).order_by("-reg_c")[:6]

    attendance_chart = {
        "labels": [e.title[:22] for e in top_events],
        "registered": [e.reg_c for e in top_events],
        "attended": [e.att_c for e in top_events],
        "absent": [max(0, e.reg_c - e.att_c) for e in top_events],
    }

    # Tables
    users_list = [
        {
            "id": u.id,
            "username": u.username,
            "display_name": u.display_name,
            "email": u.email,
            "role": u.role,
            "organization": u.organization,
            "is_active": u.is_active,
            "is_verified_organizer": u.is_verified_organizer,
            "joined": u.date_joined.strftime("%b %d, %Y"),
        }
        for u in User.objects.order_by("-date_joined")[:50]
    ]

    events_list = [serialize_event_summary(e, request.user) for e in Event.objects.select_related("category", "organizer", "venue").order_by("-created_at")[:50]]

    registrations_list = [
        {
            "id": r.id,
            "code": r.registration_code,
            "participant": r.full_name,
            "email": r.email,
            "event_title": r.event.title,
            "event_slug": r.event.slug,
            "status": r.status,
            "created_at": r.created_at.strftime("%b %d, %Y %H:%M"),
            "checked_in_at": r.checked_in_at.strftime("%b %d, %H:%M") if r.checked_in_at else None,
        }
        for r in Registration.objects.select_related("event").order_by("-created_at")[:60]
    ]

    logs_list = [
        {
            "id": l.id,
            "actor": l.actor.username if l.actor else "System",
            "action": l.action,
            "target": l.target,
            "severity": l.severity,
            "ip_address": l.ip_address or "127.0.0.1",
            "details": l.details,
            "created_at": l.created_at.strftime("%b %d, %H:%M:%S"),
        }
        for l in SecurityLog.objects.select_related("actor").order_by("-created_at")[:40]
    ]

    categories_list = list(
        Category.objects.annotate(event_count=Count("events")).values("id", "name", "slug", "icon", "color", "description", "event_count")
    )
    venues_list = list(
        Venue.objects.annotate(event_count=Count("events")).values("id", "name", "address", "city", "capacity", "is_virtual", "is_active", "event_count")
    )

    return JsonResponse(
        {
            "kpis": {
                "total_users": total_users,
                "total_organizers": total_organizers,
                "total_events": total_events,
                "active_events": active_events,
                "total_registrations": total_registrations,
                "total_attendance": total_attendance,
                "pending_approvals": pending_approvals,
                "cancelled_events": cancelled_events,
            },
            "charts": {
                "user_growth": {"labels": growth_labels, "values": growth_values},
                "event_distribution": cat_dist,
                "registration_analytics": reg_stats,
                "attendance_analytics": attendance_chart,
            },
            "users": users_list,
            "organizers": [u for u in users_list if u["role"] == User.ROLE_ORGANIZER],
            "events": events_list,
            "registrations": registrations_list,
            "security_logs": logs_list,
            "categories": categories_list,
            "venues": venues_list,
            "since": since.isoformat(),
        }
    )


@login_required
@require_POST
def api_admin_actions(request):
    if not request.user.is_admin_role:
        return JsonResponse({"error": "Administrator access required."}, status=403)

    data = _json_body(request)
    action = data.get("action")

    if action == "toggle_user_active":
        target = get_object_or_404(User, pk=data.get("user_id"))
        if target.id == request.user.id:
            return JsonResponse({"error": "You cannot suspend your own account."}, status=400)
        target.is_active = not target.is_active
        target.save(update_fields=["is_active"])
        log_security_event(request.user, "user_status_changed", target.username, "warning", f"Active: {target.is_active}", request)
        return JsonResponse({"ok": True, "is_active": target.is_active})

    if action == "verify_organizer":
        target = get_object_or_404(User, pk=data.get("user_id"))
        target.is_verified_organizer = not target.is_verified_organizer
        target.save(update_fields=["is_verified_organizer"])
        create_and_push_notification(
            target,
            Notification.CAT_SYSTEM,
            "Organizer Verification Updated",
            "Your organizer account has been verified." if target.is_verified_organizer else "Your organizer verification was paused.",
            "/dashboard/organizer/",
        )
        log_security_event(request.user, "organizer_verified", target.username, "info", f"Verified: {target.is_verified_organizer}", request)
        return JsonResponse({"ok": True, "is_verified_organizer": target.is_verified_organizer})

    if action == "change_event_status":
        ev = get_object_or_404(Event, pk=data.get("event_id"))
        new_status = data.get("status")
        if new_status not in dict(Event.STATUS_CHOICES):
            return JsonResponse({"error": "Invalid event status."}, status=400)
        ev.status = new_status
        ev.save(update_fields=["status", "updated_at"])
        broadcast_event_update(ev, reason="admin_status_change")
        log_security_event(request.user, "event_status_changed", ev.title, "info", f"Status: {new_status}", request)
        return JsonResponse({"ok": True, "status": ev.status})

    if action == "create_category":
        name = (data.get("name") or "").strip()
        if not name:
            return JsonResponse({"error": "Category name required."}, status=400)
        cat = Category.objects.create(
            name=name,
            icon=data.get("icon", "sparkles"),
            color=data.get("color", "#7C5CFC"),
            description=(data.get("description") or "").strip(),
        )
        return JsonResponse({"ok": True, "category": {"id": cat.id, "name": cat.name, "slug": cat.slug, "color": cat.color}})

    if action == "create_venue":
        name = (data.get("name") or "").strip()
        if not name:
            return JsonResponse({"error": "Venue name required."}, status=400)
        venue = Venue.objects.create(
            name=name,
            address=(data.get("address") or "").strip(),
            city=(data.get("city") or "").strip(),
            capacity=int(data.get("capacity") or 100),
            is_virtual=bool(data.get("is_virtual", False)),
        )
        return JsonResponse({"ok": True, "venue": {"id": venue.id, "name": venue.name, "city": venue.city, "capacity": venue.capacity}})

    if action == "bulk_events":
        ids = data.get("event_ids") or []
        bulk_status = data.get("status")
        if bulk_status in dict(Event.STATUS_CHOICES) and ids:
            Event.objects.filter(id__in=ids).update(status=bulk_status)
            log_security_event(request.user, "bulk_event_update", f"{len(ids)} events", "warning", f"Set to {bulk_status}", request)
            return JsonResponse({"ok": True, "updated": len(ids)})

    return JsonResponse({"error": "Unsupported admin action."}, status=400)


@login_required
@require_GET
def api_organizer_dashboard_data(request):
    if not (request.user.is_organizer_role or request.user.is_admin_role):
        return JsonResponse({"error": "Organizer access required."}, status=403)

    events_qs = Event.objects.filter(organizer=request.user).select_related("category", "venue").order_by("-start_datetime")
    regs_qs = Registration.objects.filter(event__organizer=request.user).select_related("event", "participant").order_by("-created_at")

    total_created = events_qs.count()
    published_count = events_qs.filter(status=Event.STATUS_PUBLISHED).count()
    total_regs = regs_qs.filter(status__in=[Registration.STATUS_CONFIRMED, Registration.STATUS_ATTENDED]).count()
    total_capacity = sum(e.capacity for e in events_qs.filter(status=Event.STATUS_PUBLISHED))
    available_seats = sum(e.available_seats for e in events_qs.filter(status=Event.STATUS_PUBLISHED))
    total_attendance = regs_qs.filter(status=Registration.STATUS_ATTENDED).count()
    pending_approvals = events_qs.filter(status=Event.STATUS_PENDING).count()
    waitlisted_count = regs_qs.filter(status=Registration.STATUS_WAITLISTED).count()

    # Registration growth over last 10 days
    growth_labels, growth_values = [], []
    for i in range(9, -1, -1):
        day = (timezone.now() - timedelta(days=i)).date()
        growth_labels.append(day.strftime("%b %d"))
        growth_values.append(regs_qs.filter(created_at__date=day).exclude(status=Registration.STATUS_CANCELLED).count())

    event_wise = [
        {
            "title": e.title[:22],
            "confirmed": e.confirmed_count,
            "attended": e.attended_count,
            "cancelled": e.registrations.filter(status=Registration.STATUS_CANCELLED).count(),
            "capacity": e.capacity,
        }
        for e in events_qs[:8]
    ]

    cat_dist = list(
        events_qs.values("category__name", "category__color").annotate(c=Count("id")).order_by("-c")
    )

    return JsonResponse(
        {
            "kpis": {
                "total_created": total_created,
                "published_events": published_count,
                "total_registrations": total_regs,
                "available_seats": available_seats,
                "total_capacity": total_capacity,
                "total_attendance": total_attendance,
                "pending_approvals": pending_approvals,
                "waitlisted_participants": waitlisted_count,
            },
            "charts": {
                "registration_growth": {"labels": growth_labels, "values": growth_values},
                "event_wise": event_wise,
                "category_distribution": cat_dist,
            },
            "events": [serialize_event_summary(e, request.user) for e in events_qs],
            "registrations": [
                {
                    "id": r.id,
                    "code": r.registration_code,
                    "full_name": r.full_name,
                    "email": r.email,
                    "organization": r.organization,
                    "event_id": r.event_id,
                    "event_title": r.event.title,
                    "status": r.status,
                    "waitlist_position": r.waitlist_position,
                    "checked_in_at": r.checked_in_at.strftime("%b %d, %H:%M") if r.checked_in_at else None,
                    "created_at": r.created_at.strftime("%b %d, %Y %H:%M"),
                }
                for r in regs_qs[:80]
            ],
            "announcements": [
                {
                    "id": a.id,
                    "event_title": a.event.title,
                    "title": a.title,
                    "message": a.message,
                    "created_at": a.created_at.strftime("%b %d, %H:%M"),
                }
                for a in Announcement.objects.filter(author=request.user).select_related("event")[:20]
            ],
        }
    )


@login_required
@require_POST
def api_organizer_announcement(request):
    if not (request.user.is_organizer_role or request.user.is_admin_role):
        return JsonResponse({"error": "Organizer access required."}, status=403)
    data = _json_body(request)
    event_id = data.get("event_id")
    title = (data.get("title") or "").strip()
    message = (data.get("message") or "").strip()
    if not event_id or not title or not message:
        return JsonResponse({"error": "Event, title, and message are required."}, status=400)

    ev = get_object_or_404(Event, pk=event_id)
    if not request.user.is_admin_role and ev.organizer_id != request.user.id:
        return JsonResponse({"error": "Permission denied."}, status=403)

    ann = Announcement.objects.create(event=ev, author=request.user, title=title, message=message)
    recipients = User.objects.filter(
        registrations__event=ev,
        registrations__status__in=[Registration.STATUS_CONFIRMED, Registration.STATUS_WAITLISTED],
    ).distinct()
    for recipient in recipients:
        create_and_push_notification(
            recipient=recipient,
            category=Notification.CAT_ANNOUNCEMENT,
            title=f"{ev.title}: {title}",
            message=message,
            link=f"/events/{ev.slug}/",
        )
    return JsonResponse(
        {
            "ok": True,
            "announcement": {
                "id": ann.id,
                "event_title": ev.title,
                "title": ann.title,
                "message": ann.message,
                "created_at": ann.created_at.strftime("%b %d, %H:%M"),
            },
        },
        status=201,
    )


@login_required
@require_GET
def api_participant_dashboard_data(request):
    now = timezone.now()
    regs = (
        Registration.objects.filter(participant=request.user)
        .select_related("event", "event__category", "event__venue", "event__organizer")
        .order_by("event__start_datetime")
    )

    active_regs = regs.exclude(status=Registration.STATUS_CANCELLED)
    upcoming_regs = [
        r
        for r in active_regs
        if r.event.end_datetime >= now and r.status in (Registration.STATUS_CONFIRMED, Registration.STATUS_WAITLISTED)
    ]

    favorites = [
        serialize_event_summary(f.event, request.user)
        for f in FavoriteEvent.objects.filter(user=request.user).select_related(
            "event", "event__category", "event__organizer", "event__venue"
        )
    ]

    def _serialize_reg(r: Registration) -> dict:
        return {
            "id": r.id,
            "code": r.registration_code,
            "status": r.status,
            "waitlist_position": r.waitlist_position,
            "ticket_url": f"/tickets/{r.registration_code}/",
            "ics_url": f"/tickets/{r.registration_code}/ics/",
            "created_at": r.created_at.strftime("%b %d, %Y"),
            "checked_in_at": r.checked_in_at.strftime("%b %d, %H:%M") if r.checked_in_at else None,
            "event": serialize_event_summary(r.event, request.user),
        }

    return JsonResponse(
        {
            "kpis": {
                "total_registrations": active_regs.count(),
                "upcoming_events": len(upcoming_regs),
                "attended_events": regs.filter(status=Registration.STATUS_ATTENDED).count(),
                "waitlist_positions": regs.filter(status=Registration.STATUS_WAITLISTED).count(),
            },
            "upcoming": [_serialize_reg(r) for r in upcoming_regs],
            "registrations": [_serialize_reg(r) for r in regs],
            "favorites": favorites,
        }
    )


@login_required
@require_GET
def api_notifications_list(request):
    category = request.GET.get("category", "all")
    qs = request.user.notifications.filter(is_archived=False)
    if category and category != "all":
        qs = qs.filter(category=category)
    return JsonResponse(
        {
            "notifications": [n.to_dict() for n in qs[:40]],
            "unread_count": request.user.notifications.filter(is_read=False, is_archived=False).count(),
        }
    )


@login_required
@require_POST
def api_notifications_action(request):
    data = _json_body(request)
    action = data.get("action", "mark_all_read")
    notif_id = data.get("id")

    if action == "mark_all_read":
        request.user.notifications.filter(is_read=False).update(is_read=True)
    elif action == "mark_read" and notif_id:
        request.user.notifications.filter(pk=notif_id).update(is_read=True)
    elif action == "archive" and notif_id:
        request.user.notifications.filter(pk=notif_id).update(is_archived=True)
    elif action == "delete" and notif_id:
        request.user.notifications.filter(pk=notif_id).delete()

    unread = request.user.notifications.filter(is_read=False, is_archived=False).count()
    return JsonResponse({"ok": True, "unread_count": unread})


@require_POST
def api_theme_preference(request):
    data = _json_body(request)
    theme = data.get("theme", "dark")
    if theme not in ("dark", "light"):
        theme = "dark"
    request.session["theme"] = theme
    if request.user.is_authenticated:
        request.user.theme_preference = theme
        request.user.save(update_fields=["theme_preference"])
    return JsonResponse({"ok": True, "theme": theme})


@login_required
@require_POST
def api_profile_update(request):
    data = _json_body(request)
    user = request.user
    user.first_name = (data.get("first_name", user.first_name) or "").strip()
    user.last_name = (data.get("last_name", user.last_name) or "").strip()
    user.phone = (data.get("phone", user.phone) or "").strip()
    user.organization = (data.get("organization", user.organization) or "").strip()
    user.job_title = (data.get("job_title", user.job_title) or "").strip()
    user.bio = (data.get("bio", user.bio) or "").strip()
    if data.get("theme_preference") in ("dark", "light"):
        user.theme_preference = data["theme_preference"]
        request.session["theme"] = user.theme_preference
    user.save()
    return JsonResponse({"ok": True, "display_name": user.display_name, "theme": user.theme_preference})


@login_required
@require_GET
def api_export_data(request, resource):
    """Export events, registrations, participants, or users as CSV or Excel (.xlsx)."""
    if not (request.user.is_admin_role or request.user.is_organizer_role):
        return HttpResponse("Permission denied", status=403)

    fmt = request.GET.get("format", "csv").lower()
    headers = []
    rows = []

    if resource == "registrations":
        qs = Registration.objects.select_related("event", "participant")
        if not request.user.is_admin_role:
            qs = qs.filter(event__organizer=request.user)
        headers = ["Code", "Participant", "Email", "Organization", "Event", "Status", "Registered At", "Checked In At"]
        for r in qs.order_by("-created_at"):
            rows.append(
                [
                    r.registration_code,
                    r.full_name,
                    r.email,
                    r.organization,
                    r.event.title,
                    r.status,
                    r.created_at.strftime("%Y-%m-%d %H:%M"),
                    r.checked_in_at.strftime("%Y-%m-%d %H:%M") if r.checked_in_at else "",
                ]
            )
    elif resource == "events":
        qs = Event.objects.select_related("category", "venue", "organizer")
        if not request.user.is_admin_role:
            qs = qs.filter(organizer=request.user)
        headers = ["Title", "Category", "Organizer", "Location", "Start", "End", "Capacity", "Confirmed", "Status"]
        for e in qs.order_by("start_datetime"):
            rows.append(
                [
                    e.title,
                    e.category.name,
                    e.organizer.display_name,
                    e.location_label,
                    e.start_datetime.strftime("%Y-%m-%d %H:%M"),
                    e.end_datetime.strftime("%Y-%m-%d %H:%M"),
                    e.capacity,
                    e.confirmed_count,
                    e.status,
                ]
            )
    elif resource == "users" and request.user.is_admin_role:
        headers = ["Username", "Name", "Email", "Role", "Organization", "Active", "Joined"]
        for u in User.objects.order_by("-date_joined"):
            rows.append(
                [u.username, u.display_name, u.email, u.role, u.organization, "Yes" if u.is_active else "No", u.date_joined.strftime("%Y-%m-%d")]
            )
    else:
        return HttpResponse("Unknown or unauthorized export resource", status=400)

    if fmt == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = resource.capitalize()
        ws.append(headers)
        for row in rows:
            ws.append(row)
        out = io.BytesIO()
        wb.save(out)
        out.seek(0)
        resp = HttpResponse(
            out.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = f'attachment; filename="eventflow-{resource}.xlsx"'
        return resp

    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="eventflow-{resource}.csv"'
    writer = csv.writer(resp)
    writer.writerow(headers)
    writer.writerows(rows)
    return resp


@require_POST
def api_contact_submit(request):
    data = _json_body(request)
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    message = (data.get("message") or "").strip()
    if len(name) < 2 or "@" not in email or len(message) < 5:
        return JsonResponse({"error": "Please provide your name, a valid email, and a message."}, status=400)

    for admin_user in User.objects.filter(role=User.ROLE_ADMIN, is_active=True)[:3]:
        create_and_push_notification(
            recipient=admin_user,
            category=Notification.CAT_SYSTEM,
            title=f"Contact Inquiry from {name}",
            message=f"{email}: {message[:180]}",
            link="/dashboard/admin/",
        )
    log_security_event(request.user, "contact_inquiry", email, "info", message[:200], request)
    return JsonResponse({"ok": True, "message": "Thank you! Our team has received your inquiry."})

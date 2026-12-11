"""Domain services for EventFlow: conflict detection, atomic registration, QR generation, and WebSocket broadcasts."""
import base64
import io
import logging
from datetime import timedelta
from typing import Iterable, Optional

import qrcode
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from .models import Event, Notification, Registration, SecurityLog, Speaker, User, Venue

logger = logging.getLogger(__name__)


def get_client_ip(request) -> Optional[str]:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_security_event(actor, action: str, target: str = "", severity: str = "info", details: str = "", request=None):
    ip = get_client_ip(request) if request else None
    SecurityLog.objects.create(
        actor=actor if (actor and getattr(actor, "is_authenticated", False)) else None,
        action=action,
        target=target,
        ip_address=ip,
        severity=severity,
        details=details,
    )


def serialize_event_summary(event: Event, user=None) -> dict:
    """Serialize an Event instance for JSON APIs and WebSocket payloads."""
    confirmed = event.confirmed_count
    waitlisted = event.waitlisted_count
    available = max(0, event.capacity - confirmed)
    is_favorited = False
    user_registration = None
    if user and getattr(user, "is_authenticated", False):
        is_favorited = event.favorited_by.filter(user=user).exists()
        reg = event.registrations.filter(participant=user).exclude(status=Registration.STATUS_CANCELLED).first()
        if reg:
            user_registration = {
                "id": reg.id,
                "code": reg.registration_code,
                "status": reg.status,
                "waitlist_position": reg.waitlist_position,
            }

    return {
        "id": event.id,
        "title": event.title,
        "slug": event.slug,
        "summary": event.summary,
        "category": {
            "id": event.category_id,
            "name": event.category.name,
            "slug": event.category.slug,
            "color": event.category.color,
            "icon": event.category.icon,
        },
        "organizer": {
            "id": event.organizer_id,
            "name": event.organizer.display_name,
            "organization": event.organizer.organization,
            "verified": event.organizer.is_verified_organizer,
        },
        "venue": (
            {
                "id": event.venue_id,
                "name": event.venue.name,
                "city": event.venue.city,
                "capacity": event.venue.capacity,
            }
            if event.venue
            else None
        ),
        "location_label": event.location_label,
        "start_datetime": event.start_datetime.isoformat(),
        "end_datetime": event.end_datetime.isoformat(),
        "registration_deadline": event.registration_deadline.isoformat() if event.registration_deadline else None,
        "capacity": event.capacity,
        "confirmed_count": confirmed,
        "waitlisted_count": waitlisted,
        "available_seats": available,
        "fill_percentage": min(100, round((confirmed / event.capacity) * 100)) if event.capacity else 100,
        "is_full": available <= 0,
        "is_registration_open": event.is_registration_open,
        "is_free": event.is_free,
        "price": float(event.price),
        "is_online": event.is_online,
        "status": event.status,
        "banner_theme": event.banner_theme,
        "is_featured": event.is_featured,
        "is_favorited": is_favorited,
        "user_registration": user_registration,
        "url": f"/events/{event.slug}/",
    }


def check_scheduling_conflicts(
    *,
    start_dt,
    end_dt,
    organizer_id: int,
    venue_id: Optional[int] = None,
    is_online: bool = False,
    speaker_ids: Optional[Iterable[int]] = None,
    exclude_event_id: Optional[int] = None,
) -> dict:
    """
    Validate venue, organizer, and speaker availability across overlapping intervals.
    Returns {"has_conflict": bool, "conflicts": [...], "alternatives": [...]}.
    """
    if end_dt <= start_dt:
        return {
            "has_conflict": True,
            "conflicts": [
                {
                    "type": "invalid_range",
                    "resource_name": "Time Range",
                    "message": "End date/time must be after start date/time.",
                }
            ],
            "alternatives": [],
        }

    base_qs = Event.objects.exclude(status=Event.STATUS_CANCELLED)
    if exclude_event_id:
        base_qs = base_qs.exclude(pk=exclude_event_id)

    overlap_qs = base_qs.filter(start_datetime__lt=end_dt, end_datetime__gt=start_dt).select_related(
        "venue", "organizer"
    )

    conflicts = []
    speaker_id_list = [int(s) for s in (speaker_ids or []) if str(s).isdigit()]

    # Venue conflict
    if not is_online and venue_id:
        for ev in overlap_qs.filter(venue_id=venue_id, is_online=False):
            conflicts.append(
                {
                    "type": "venue",
                    "resource_name": ev.venue.name if ev.venue else "Selected Venue",
                    "conflicting_event_id": ev.id,
                    "conflicting_event_title": ev.title,
                    "start": ev.start_datetime.isoformat(),
                    "end": ev.end_datetime.isoformat(),
                    "message": f"Venue '{ev.venue.name}' is booked for '{ev.title}'.",
                }
            )

    # Organizer conflict
    for ev in overlap_qs.filter(organizer_id=organizer_id):
        conflicts.append(
            {
                "type": "organizer",
                "resource_name": ev.organizer.display_name,
                "conflicting_event_id": ev.id,
                "conflicting_event_title": ev.title,
                "start": ev.start_datetime.isoformat(),
                "end": ev.end_datetime.isoformat(),
                "message": f"Organizer is already scheduled for '{ev.title}'.",
            }
        )

    # Speaker conflict
    if speaker_id_list:
        speaker_events = overlap_qs.filter(speakers__id__in=speaker_id_list).distinct()
        for ev in speaker_events:
            busy_speakers = list(ev.speakers.filter(id__in=speaker_id_list).values_list("name", flat=True))
            conflicts.append(
                {
                    "type": "speaker",
                    "resource_name": ", ".join(busy_speakers),
                    "conflicting_event_id": ev.id,
                    "conflicting_event_title": ev.title,
                    "start": ev.start_datetime.isoformat(),
                    "end": ev.end_datetime.isoformat(),
                    "message": f"Speaker(s) {', '.join(busy_speakers)} booked for '{ev.title}'.",
                }
            )

    alternatives = []
    if conflicts:
        duration = end_dt - start_dt
        # Probe candidate slots over the next 72 hours in 1-hour increments
        probe_start = start_dt + timedelta(hours=1)
        attempts = 0
        while len(alternatives) < 3 and attempts < 48:
            attempts += 1
            probe_end = probe_start + duration
            # Keep business/event hours reasonable (08:00 - 21:00 UTC)
            if 8 <= probe_start.hour <= 20:
                probe_overlap = base_qs.filter(start_datetime__lt=probe_end, end_datetime__gt=probe_start)
                busy = probe_overlap.filter(organizer_id=organizer_id).exists()
                if not busy and not is_online and venue_id:
                    busy = probe_overlap.filter(venue_id=venue_id, is_online=False).exists()
                if not busy and speaker_id_list:
                    busy = probe_overlap.filter(speakers__id__in=speaker_id_list).exists()
                if not busy:
                    alternatives.append(
                        {
                            "start": probe_start.isoformat(),
                            "end": probe_end.isoformat(),
                            "label": probe_start.strftime("%b %d, %Y · %I:%M %p")
                            + " – "
                            + probe_end.strftime("%I:%M %p"),
                        }
                    )
            probe_start += timedelta(hours=1)

    return {
        "has_conflict": len(conflicts) > 0,
        "conflicts": conflicts,
        "alternatives": alternatives,
    }


def _group_send(group_name: str, payload: dict):
    """Safely send a message to a Channels group."""
    try:
        channel_layer = get_channel_layer()
        if channel_layer is not None:
            async_to_sync(channel_layer.group_send)(group_name, payload)
    except Exception as exc:  # pragma: no cover - defensive fallback
        logger.warning("Channel broadcast skipped for %s: %s", group_name, exc)


def create_and_push_notification(
    recipient: User,
    category: str,
    title: str,
    message: str,
    link: str = "",
) -> Notification:
    """Persist a Notification and push it via WebSockets to the user's channel group."""
    notif = Notification.objects.create(
        recipient=recipient,
        category=category,
        title=title,
        message=message,
        link=link,
    )
    _group_send(
        f"user_{recipient.id}",
        {
            "type": "notification_event",
            "notification": notif.to_dict(),
            "unread_count": recipient.notifications.filter(is_read=False, is_archived=False).count(),
        },
    )
    return notif


def broadcast_event_update(event: Event, reason: str = "registration_update"):
    """Broadcast real-time capacity, registration count, and status to subscribers."""
    confirmed = event.registrations.filter(
        status__in=[Registration.STATUS_CONFIRMED, Registration.STATUS_ATTENDED]
    ).count()
    waitlisted = event.registrations.filter(status=Registration.STATUS_WAITLISTED).count()
    available = max(0, event.capacity - confirmed)
    payload = {
        "type": "event_update",
        "reason": reason,
        "event": {
            "id": event.id,
            "slug": event.slug,
            "title": event.title,
            "status": event.status,
            "capacity": event.capacity,
            "confirmed_count": confirmed,
            "waitlisted_count": waitlisted,
            "available_seats": available,
            "fill_percentage": min(100, round((confirmed / event.capacity) * 100)) if event.capacity else 100,
            "is_full": available <= 0,
            "start_datetime": event.start_datetime.isoformat(),
            "end_datetime": event.end_datetime.isoformat(),
        },
    }
    _group_send(f"event_{event.id}", payload)
    _group_send("platform_live", payload)


def register_participant_for_event(
    *,
    event_id: int,
    user: User,
    full_name: str,
    email: str,
    phone: str = "",
    organization: str = "",
    notes: str = "",
    eligibility_confirmed: bool = True,
    allow_waitlist: bool = True,
) -> tuple[Optional[Registration], Optional[str]]:
    """
    Atomically register a participant for an event.
    Prevents duplicate active registrations and server-side overbooking.
    """
    if not eligibility_confirmed:
        return None, "You must confirm the event eligibility requirements before submitting."

    with transaction.atomic():
        event = Event.objects.select_for_update().select_related("organizer").get(pk=event_id)

        if event.status != Event.STATUS_PUBLISHED:
            return None, "This event is not currently accepting registrations."

        now = timezone.now()
        if event.registration_deadline and now > event.registration_deadline:
            return None, "The registration deadline for this event has passed."
        if now > event.end_datetime:
            return None, "This event has already ended."

        existing = (
            Registration.objects.filter(event=event, participant=user)
            .exclude(status=Registration.STATUS_CANCELLED)
            .first()
        )
        if existing:
            return None, f"You already have an active registration ({existing.registration_code}) for this event."

        confirmed_count = Registration.objects.filter(
            event=event,
            status__in=[Registration.STATUS_CONFIRMED, Registration.STATUS_ATTENDED],
        ).count()

        if confirmed_count < event.capacity:
            status = Registration.STATUS_CONFIRMED
            waitlist_pos = None
        elif allow_waitlist:
            status = Registration.STATUS_WAITLISTED
            last_pos = (
                Registration.objects.filter(event=event, status=Registration.STATUS_WAITLISTED).count()
            )
            waitlist_pos = last_pos + 1
        else:
            return None, "This event is currently at full capacity."

        reg = Registration.objects.create(
            event=event,
            participant=user,
            full_name=full_name.strip() or user.display_name,
            email=email.strip() or user.email,
            phone=phone.strip(),
            organization=organization.strip(),
            notes=notes.strip(),
            eligibility_confirmed=eligibility_confirmed,
            status=status,
            waitlist_position=waitlist_pos,
        )

    # Post-commit notifications and WebSocket broadcasts
    if reg.status == Registration.STATUS_CONFIRMED:
        create_and_push_notification(
            recipient=user,
            category=Notification.CAT_REGISTRATION,
            title=f"Registration Confirmed: {event.title}",
            message=f"Ticket {reg.registration_code} is confirmed. View your QR pass anytime.",
            link=f"/tickets/{reg.registration_code}/",
        )
        create_and_push_notification(
            recipient=event.organizer,
            category=Notification.CAT_REGISTRATION,
            title=f"New Registration for {event.title}",
            message=f"{reg.full_name} registered ({reg.registration_code}).",
            link="/dashboard/organizer/",
        )
    else:
        create_and_push_notification(
            recipient=user,
            category=Notification.CAT_WAITLIST,
            title=f"Added to Waitlist: {event.title}",
            message=f"You are #{reg.waitlist_position} on the waiting list for {event.title}.",
            link="/dashboard/participant/",
        )

    broadcast_event_update(event, reason="new_registration")
    return reg, None


def cancel_registration(reg: Registration, actor: User) -> tuple[bool, str]:
    """Cancel a registration and promote the next waitlisted participant if a seat opens."""
    if reg.status == Registration.STATUS_CANCELLED:
        return False, "Registration is already cancelled."
    if reg.status == Registration.STATUS_ATTENDED:
        return False, "Attended registrations cannot be cancelled."

    promoted_reg = None
    with transaction.atomic():
        reg = Registration.objects.select_for_update().select_related("event", "participant").get(pk=reg.pk)
        was_confirmed = reg.status == Registration.STATUS_CONFIRMED
        was_waitlisted = reg.status == Registration.STATUS_WAITLISTED
        old_pos = reg.waitlist_position

        reg.status = Registration.STATUS_CANCELLED
        reg.waitlist_position = None
        reg.save(update_fields=["status", "waitlist_position", "updated_at"])

        if was_waitlisted and old_pos:
            Registration.objects.filter(
                event=reg.event,
                status=Registration.STATUS_WAITLISTED,
                waitlist_position__gt=old_pos,
            ).update(waitlist_position=F("waitlist_position") - 1)

        if was_confirmed and reg.event.status == Event.STATUS_PUBLISHED:
            next_wait = (
                Registration.objects.filter(event=reg.event, status=Registration.STATUS_WAITLISTED)
                .order_by("waitlist_position", "created_at")
                .first()
            )
            if next_wait:
                next_wait.status = Registration.STATUS_CONFIRMED
                next_wait.waitlist_position = None
                next_wait.save(update_fields=["status", "waitlist_position", "updated_at"])
                promoted_reg = next_wait
                # Shift remaining waitlist positions
                Registration.objects.filter(
                    event=reg.event,
                    status=Registration.STATUS_WAITLISTED,
                    waitlist_position__gt=1,
                ).update(waitlist_position=F("waitlist_position") - 1)

    create_and_push_notification(
        recipient=reg.participant,
        category=Notification.CAT_CANCELLATION,
        title=f"Registration Cancelled: {reg.event.title}",
        message=f"Registration {reg.registration_code} has been cancelled.",
        link="/events/",
    )

    if promoted_reg:
        create_and_push_notification(
            recipient=promoted_reg.participant,
            category=Notification.CAT_WAITLIST,
            title=f"Seat Confirmed from Waitlist: {reg.event.title}",
            message=f"A seat opened up! Ticket {promoted_reg.registration_code} is now confirmed.",
            link=f"/tickets/{promoted_reg.registration_code}/",
        )

    broadcast_event_update(reg.event, reason="registration_cancelled")
    return True, "Registration cancelled successfully."


def generate_qr_data_uri(payload: str) -> str:
    """Generate a PNG QR code as a base64 data URI."""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0B1020", back_color="#FFFFFF")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"

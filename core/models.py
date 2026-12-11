"""Database models for EVENTFLOW."""
import secrets
import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class User(AbstractUser):
    """Custom user model with EventFlow roles and UI preferences."""

    ROLE_ADMIN = "admin"
    ROLE_ORGANIZER = "organizer"
    ROLE_PARTICIPANT = "participant"
    ROLE_CHOICES = [
        (ROLE_ADMIN, "Administrator"),
        (ROLE_ORGANIZER, "Organizer"),
        (ROLE_PARTICIPANT, "Participant"),
    ]

    THEME_DARK = "dark"
    THEME_LIGHT = "light"
    THEME_CHOICES = [
        (THEME_DARK, "Dark"),
        (THEME_LIGHT, "Light"),
    ]

    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_PARTICIPANT, db_index=True)
    phone = models.CharField(max_length=30, blank=True)
    organization = models.CharField(max_length=150, blank=True)
    job_title = models.CharField(max_length=120, blank=True)
    bio = models.TextField(blank=True)
    theme_preference = models.CharField(max_length=10, choices=THEME_CHOICES, default=THEME_DARK)
    is_verified_organizer = models.BooleanField(default=False)
    avatar_color = models.CharField(max_length=16, default="#7C5CFC")
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def display_name(self) -> str:
        full = f"{self.first_name} {self.last_name}".strip()
        return full or self.username

    @property
    def initials(self) -> str:
        parts = self.display_name.split()
        if len(parts) >= 2:
            return f"{parts[0][0]}{parts[1][0]}".upper()
        return self.display_name[:2].upper()

    @property
    def is_admin_role(self) -> bool:
        return self.role == self.ROLE_ADMIN or self.is_superuser

    @property
    def is_organizer_role(self) -> bool:
        return self.role == self.ROLE_ORGANIZER

    @property
    def is_participant_role(self) -> bool:
        return self.role == self.ROLE_PARTICIPANT


class Category(models.Model):
    """Event category with visual icon and semantic accent color."""

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True)
    icon = models.CharField(max_length=40, default="sparkles")
    color = models.CharField(max_length=16, default="#7C5CFC")
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Categories"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class Venue(models.Model):
    """Physical or virtual venue with capacity and availability."""

    name = models.CharField(max_length=160)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    capacity = models.PositiveIntegerField(default=100)
    is_virtual = models.BooleanField(default=False)
    amenities = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.city or 'Virtual'})"


class Speaker(models.Model):
    """Event speaker with schedule conflict tracking."""

    name = models.CharField(max_length=140)
    title = models.CharField(max_length=140, blank=True)
    company = models.CharField(max_length=140, blank=True)
    bio = models.TextField(blank=True)
    email = models.EmailField(blank=True)
    organizer = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_speakers",
    )

    class Meta:
        ordering = ["name"]

    @property
    def initials(self) -> str:
        parts = self.name.split()
        if len(parts) >= 2:
            return f"{parts[0][0]}{parts[1][0]}".upper()
        return self.name[:2].upper()

    def __str__(self) -> str:
        return self.name


class Event(models.Model):
    """Core event model supporting capacity, scheduling, and real-time updates."""

    STATUS_DRAFT = "draft"
    STATUS_PENDING = "pending"
    STATUS_PUBLISHED = "published"
    STATUS_CANCELLED = "cancelled"
    STATUS_COMPLETED = "completed"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_PENDING, "Pending Approval"),
        (STATUS_PUBLISHED, "Published"),
        (STATUS_CANCELLED, "Cancelled"),
        (STATUS_COMPLETED, "Completed"),
    ]

    BANNER_THEMES = [
        ("aurora", "Aurora Violet"),
        ("cyber", "Cobalt Pulse"),
        ("emerald", "Emerald Horizon"),
        ("sunset", "Amber Glow"),
        ("indigo", "Deep Indigo"),
    ]

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True)
    summary = models.CharField(max_length=280, blank=True)
    description = models.TextField()
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="events")
    organizer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="organized_events")
    venue = models.ForeignKey(Venue, on_delete=models.SET_NULL, null=True, blank=True, related_name="events")
    speakers = models.ManyToManyField(Speaker, blank=True, related_name="events")

    start_datetime = models.DateTimeField(db_index=True)
    end_datetime = models.DateTimeField(db_index=True)
    registration_deadline = models.DateTimeField(null=True, blank=True)

    capacity = models.PositiveIntegerField(default=100)
    is_free = models.BooleanField(default=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    is_online = models.BooleanField(default=False)
    online_url = models.URLField(blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PUBLISHED, db_index=True)
    banner_theme = models.CharField(max_length=24, choices=BANNER_THEMES, default="aurora")
    banner_image_url = models.CharField(max_length=300, blank=True)

    eligibility_requirements = models.TextField(blank=True)
    rules = models.TextField(blank=True)
    schedule_items = models.JSONField(default=list, blank=True)
    contact_email = models.EmailField(blank=True)
    is_featured = models.BooleanField(default=False, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start_datetime"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:180] or "event"
            candidate = base
            counter = 1
            while Event.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                candidate = f"{base}-{counter}"
                counter += 1
            self.slug = candidate
        if not self.registration_deadline and self.start_datetime:
            self.registration_deadline = self.start_datetime
        super().save(*args, **kwargs)

    @property
    def confirmed_count(self) -> int:
        if hasattr(self, "_confirmed_count"):
            return self._confirmed_count
        return self.registrations.filter(
            status__in=[Registration.STATUS_CONFIRMED, Registration.STATUS_ATTENDED]
        ).count()

    @property
    def waitlisted_count(self) -> int:
        if hasattr(self, "_waitlisted_count"):
            return self._waitlisted_count
        return self.registrations.filter(status=Registration.STATUS_WAITLISTED).count()

    @property
    def attended_count(self) -> int:
        return self.registrations.filter(status=Registration.STATUS_ATTENDED).count()

    @property
    def available_seats(self) -> int:
        return max(0, self.capacity - self.confirmed_count)

    @property
    def is_full(self) -> bool:
        return self.available_seats <= 0

    @property
    def fill_percentage(self) -> int:
        if self.capacity <= 0:
            return 100
        return min(100, round((self.confirmed_count / self.capacity) * 100))

    @property
    def is_registration_open(self) -> bool:
        if self.status != self.STATUS_PUBLISHED:
            return False
        now = timezone.now()
        if self.registration_deadline and now > self.registration_deadline:
            return False
        if now > self.end_datetime:
            return False
        return True

    @property
    def location_label(self) -> str:
        if self.is_online:
            return "Online Live Stream"
        if self.venue:
            return f"{self.venue.name}, {self.venue.city}".strip(", ")
        return "Location TBA"

    def __str__(self) -> str:
        return self.title


class Registration(models.Model):
    """Participant registration with QR ticket and waitlist support."""

    STATUS_CONFIRMED = "confirmed"
    STATUS_WAITLISTED = "waitlisted"
    STATUS_CANCELLED = "cancelled"
    STATUS_ATTENDED = "attended"
    STATUS_CHOICES = [
        (STATUS_CONFIRMED, "Confirmed"),
        (STATUS_WAITLISTED, "Waitlisted"),
        (STATUS_CANCELLED, "Cancelled"),
        (STATUS_ATTENDED, "Attended"),
    ]

    registration_code = models.CharField(max_length=24, unique=True, editable=False)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="registrations")
    participant = models.ForeignKey(User, on_delete=models.CASCADE, related_name="registrations")

    full_name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    organization = models.CharField(max_length=150, blank=True)
    notes = models.TextField(blank=True)
    eligibility_confirmed = models.BooleanField(default=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_CONFIRMED, db_index=True)
    waitlist_position = models.PositiveIntegerField(null=True, blank=True)
    qr_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    checked_in_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.registration_code:
            self.registration_code = f"EF-{timezone.now().year}-{secrets.token_hex(3).upper()}"
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.registration_code} ({self.participant.username} -> {self.event.title})"


class FavoriteEvent(models.Model):
    """Saved/bookmarked events per user."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="favorite_events")
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="favorited_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "event")
        ordering = ["-created_at"]


class Notification(models.Model):
    """Real-time user notifications."""

    CAT_REGISTRATION = "registration"
    CAT_CANCELLATION = "cancellation"
    CAT_REMINDER = "reminder"
    CAT_SCHEDULE = "schedule"
    CAT_WAITLIST = "waitlist"
    CAT_ANNOUNCEMENT = "announcement"
    CAT_SYSTEM = "system"
    CATEGORY_CHOICES = [
        (CAT_REGISTRATION, "Registration"),
        (CAT_CANCELLATION, "Cancellation"),
        (CAT_REMINDER, "Reminder"),
        (CAT_SCHEDULE, "Schedule Update"),
        (CAT_WAITLIST, "Waitlist Update"),
        (CAT_ANNOUNCEMENT, "Announcement"),
        (CAT_SYSTEM, "System"),
    ]

    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    category = models.CharField(max_length=24, choices=CATEGORY_CHOICES, default=CAT_SYSTEM)
    title = models.CharField(max_length=160)
    message = models.TextField()
    link = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    is_archived = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "category": self.category,
            "title": self.title,
            "message": self.message,
            "link": self.link,
            "is_read": self.is_read,
            "created_at": self.created_at.isoformat(),
        }


class Announcement(models.Model):
    """Organizer announcements broadcast to event participants."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="announcements")
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="announcements")
    title = models.CharField(max_length=160)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class SecurityLog(models.Model):
    """Audit trail for administrative and security-critical actions."""

    SEV_INFO = "info"
    SEV_WARNING = "warning"
    SEV_CRITICAL = "critical"
    SEVERITY_CHOICES = [
        (SEV_INFO, "Info"),
        (SEV_WARNING, "Warning"),
        (SEV_CRITICAL, "Critical"),
    ]

    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="security_logs")
    action = models.CharField(max_length=120)
    target = models.CharField(max_length=180, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    severity = models.CharField(max_length=16, choices=SEVERITY_CHOICES, default=SEV_INFO)
    details = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

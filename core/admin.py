"""Django Admin registration for EventFlow models."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import Announcement, Category, Event, FavoriteEvent, Notification, Registration, SecurityLog, Speaker, User, Venue


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "email", "role", "organization", "is_verified_organizer", "is_active")
    list_filter = ("role", "is_verified_organizer", "is_active")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("EventFlow Profile", {"fields": ("role", "phone", "organization", "job_title", "bio", "theme_preference", "is_verified_organizer")}),
    )


admin.site.register(Category)
admin.site.register(Venue)
admin.site.register(Speaker)
admin.site.register(Event)
admin.site.register(Registration)
admin.site.register(FavoriteEvent)
admin.site.register(Notification)
admin.site.register(Announcement)
admin.site.register(SecurityLog)

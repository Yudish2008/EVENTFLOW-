"""Global template context processors for EventFlow."""
from .models import Category


def global_ui_context(request):
    user = getattr(request, "user", None)
    unread_count = 0
    theme = request.session.get("theme", "dark")
    if user and user.is_authenticated:
        unread_count = user.notifications.filter(is_read=False, is_archived=False).count()
        theme = user.theme_preference or theme
    return {
        "nav_categories": Category.objects.all()[:8],
        "unread_notifications_count": unread_count,
        "initial_theme": theme,
    }

"""URL patterns for EventFlow pages and JSON APIs."""
from django.urls import path
from . import api_views, views

urlpatterns = [
    # Pages
    path("", views.landing_view, name="landing"),
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),
    path("events/", views.event_discovery_view, name="event_discovery"),
    path("events/create/", views.event_create_view, name="event_create"),
    path("events/<slug:slug>/", views.event_details_view, name="event_details"),
    path("tickets/<str:registration_code>/", views.ticket_view, name="ticket_view"),
    path("tickets/<str:registration_code>/ics/", views.ticket_ics_view, name="ticket_ics"),
    path("scheduling/", views.scheduling_calendar_view, name="scheduling_calendar"),
    path("analytics/", views.analytics_reports_view, name="analytics_reports"),
    path("dashboard/", views.dashboard_redirect_view, name="dashboard_redirect"),
    path("dashboard/admin/", views.admin_dashboard_view, name="admin_dashboard"),
    path("dashboard/organizer/", views.organizer_dashboard_view, name="organizer_dashboard"),
    path("dashboard/participant/", views.participant_dashboard_view, name="participant_dashboard"),

    # JSON APIs
    path("api/bootstrap/", api_views.api_bootstrap, name="api_bootstrap"),
    path("api/stats/platform/", api_views.api_platform_stats, name="api_platform_stats"),
    path("api/events/", api_views.api_events_list, name="api_events_list"),
    path("api/events/create/", api_views.api_event_create, name="api_event_create"),
    path("api/events/<int:event_id>/update/", api_views.api_event_update, name="api_event_update"),
    path("api/events/<int:event_id>/delete/", api_views.api_event_delete, name="api_event_delete"),
    path("api/events/<int:event_id>/favorite/", api_views.api_toggle_favorite, name="api_toggle_favorite"),
    path("api/events/<int:event_id>/register/", api_views.api_event_register, name="api_event_register"),
    path("api/registrations/<int:reg_id>/cancel/", api_views.api_registration_cancel, name="api_registration_cancel"),
    path("api/registrations/checkin/", api_views.api_registration_checkin, name="api_registration_checkin"),
    path("api/calendar/events/", api_views.api_calendar_events, name="api_calendar_events"),
    path("api/calendar/check-conflicts/", api_views.api_calendar_check_conflicts, name="api_calendar_check_conflicts"),
    path("api/calendar/reschedule/", api_views.api_calendar_reschedule, name="api_calendar_reschedule"),
    path("api/dashboard/admin/data/", api_views.api_admin_dashboard_data, name="api_admin_dashboard_data"),
    path("api/admin/actions/", api_views.api_admin_actions, name="api_admin_actions"),
    path("api/dashboard/organizer/data/", api_views.api_organizer_dashboard_data, name="api_organizer_dashboard_data"),
    path("api/organizer/announcements/", api_views.api_organizer_announcement, name="api_organizer_announcement"),
    path("api/dashboard/participant/data/", api_views.api_participant_dashboard_data, name="api_participant_dashboard_data"),
    path("api/notifications/", api_views.api_notifications_list, name="api_notifications_list"),
    path("api/notifications/action/", api_views.api_notifications_action, name="api_notifications_action"),
    path("api/preferences/theme/", api_views.api_theme_preference, name="api_theme_preference"),
    path("api/profile/update/", api_views.api_profile_update, name="api_profile_update"),
    path("api/export/<str:resource>/", api_views.api_export_data, name="api_export_data"),
    path("api/contact/", api_views.api_contact_submit, name="api_contact_submit"),
]

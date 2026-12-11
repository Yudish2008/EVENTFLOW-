"""WebSocket URL routing for EventFlow."""
from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    re_path(r"^ws/live/$", consumers.LiveUpdatesConsumer.as_asgi()),
    re_path(r"^ws/events/(?P<event_id>\d+)/$", consumers.LiveUpdatesConsumer.as_asgi()),
]

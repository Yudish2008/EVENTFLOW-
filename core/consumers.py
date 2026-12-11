"""Django Channels WebSocket consumers for real-time EventFlow updates."""
import json
from channels.generic.websocket import AsyncWebsocketConsumer


class LiveUpdatesConsumer(AsyncWebsocketConsumer):
    """
    Streams real-time updates for:
    - Platform-wide live stats and featured event seat changes ('platform_live')
    - Specific event room ('event_<id>') when viewing an event details page
    - Authenticated user notifications ('user_<id>')
    """

    async def connect(self):
        self.user = self.scope.get("user")
        self.event_id = self.scope.get("url_route", {}).get("kwargs", {}).get("event_id")
        self.groups_joined = ["platform_live"]

        await self.channel_layer.group_add("platform_live", self.channel_name)

        if self.event_id:
            group_name = f"event_{self.event_id}"
            self.groups_joined.append(group_name)
            await self.channel_layer.group_add(group_name, self.channel_name)

        if self.user and self.user.is_authenticated:
            user_group = f"user_{self.user.id}"
            self.groups_joined.append(user_group)
            await self.channel_layer.group_add(user_group, self.channel_name)

        await self.accept()
        await self.send(
            text_data=json.dumps(
                {
                    "type": "connection_established",
                    "authenticated": bool(self.user and self.user.is_authenticated),
                    "role": getattr(self.user, "role", "guest") if (self.user and self.user.is_authenticated) else "guest",
                }
            )
        )

    async def disconnect(self, close_code):
        for group_name in getattr(self, "groups_joined", []):
            await self.channel_layer.group_discard(group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data:
            return
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            return

        action = data.get("action")
        if action == "ping":
            await self.send(text_data=json.dumps({"type": "pong"}))
        elif action == "subscribe_event" and data.get("event_id"):
            ev_id = str(data["event_id"])
            if ev_id.isdigit():
                group_name = f"event_{ev_id}"
                if group_name not in self.groups_joined:
                    self.groups_joined.append(group_name)
                    await self.channel_layer.group_add(group_name, self.channel_name)

    async def event_update(self, event):
        await self.send(
            text_data=json.dumps(
                {
                    "type": "event_update",
                    "reason": event.get("reason"),
                    "event": event.get("event"),
                }
            )
        )

    async def notification_event(self, event):
        if self.user and self.user.is_authenticated:
            await self.send(
                text_data=json.dumps(
                    {
                        "type": "notification",
                        "notification": event.get("notification"),
                        "unread_count": event.get("unread_count", 0),
                    }
                )
            )

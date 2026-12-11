"""Automated integration, security, scheduling, and WebSocket tests for EVENTFLOW."""
import json
from datetime import timedelta

from channels.testing import WebsocketCommunicator
from django.test import Client, TestCase, TransactionTestCase
from django.utils import timezone

from core.models import Category, Event, Notification, Registration, Speaker, User, Venue
from eventflow.asgi import application


class EventFlowCoreTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_t", email="admin@t.io", password="Password123!", role=User.ROLE_ADMIN, is_staff=True
        )
        self.org1 = User.objects.create_user(
            username="org1_t", email="org1@t.io", password="Password123!", role=User.ROLE_ORGANIZER, is_verified_organizer=True
        )
        self.org2 = User.objects.create_user(
            username="org2_t", email="org2@t.io", password="Password123!", role=User.ROLE_ORGANIZER, is_verified_organizer=True
        )
        self.part1 = User.objects.create_user(
            username="part1_t", email="part1@t.io", password="Password123!", role=User.ROLE_PARTICIPANT
        )
        self.part2 = User.objects.create_user(
            username="part2_t", email="part2@t.io", password="Password123!", role=User.ROLE_PARTICIPANT
        )

        self.cat = Category.objects.create(name="Technical", slug="technical", color="#7C5CFC")
        self.venue = Venue.objects.create(name="Main Hall", city="SF", capacity=200)
        self.speaker = Speaker.objects.create(name="Dr. Ada", company="Compute", organizer=self.org1)

        base_start = timezone.now() + timedelta(days=5)
        self.event = Event.objects.create(
            title="Realtime Summit",
            summary="Testing summit",
            description="Full description for testing summit.",
            category=self.cat,
            organizer=self.org1,
            venue=self.venue,
            start_datetime=base_start,
            end_datetime=base_start + timedelta(hours=3),
            capacity=1,
            status=Event.STATUS_PUBLISHED,
            is_featured=True,
        )
        self.event.speakers.add(self.speaker)
        self.client = Client()

    def test_landing_and_discovery_pages_and_api(self):
        r1 = self.client.get("/")
        self.assertEqual(r1.status_code, 200)
        self.assertContains(r1, "EVENTFLOW")

        r2 = self.client.get("/events/")
        self.assertEqual(r2.status_code, 200)

        api = self.client.get("/api/events/?q=Realtime&category=technical")
        self.assertEqual(api.status_code, 200)
        data = api.json()
        self.assertEqual(len(data["events"]), 1)
        self.assertEqual(data["events"][0]["title"], "Realtime Summit")

    def test_rbac_enforcement_across_roles(self):
        self.client.force_login(self.part1)
        self.assertEqual(self.client.get("/dashboard/admin/").status_code, 403)
        self.assertEqual(self.client.get("/dashboard/organizer/").status_code, 403)
        self.assertEqual(self.client.get("/api/dashboard/admin/data/").status_code, 403)
        self.assertEqual(self.client.get("/api/export/registrations/").status_code, 403)

        # Participant cannot reschedule an event
        res = self.client.post(
            "/api/calendar/reschedule/",
            data=json.dumps(
                {
                    "event_id": self.event.id,
                    "start_datetime": (self.event.start_datetime + timedelta(days=1)).isoformat(),
                    "end_datetime": (self.event.end_datetime + timedelta(days=1)).isoformat(),
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 403)

        # Organizer 2 cannot edit Organizer 1's event
        self.client.force_login(self.org2)
        res2 = self.client.post(
            f"/api/events/{self.event.id}/update/",
            data=json.dumps({"title": "Hijacked Title"}),
            content_type="application/json",
        )
        self.assertEqual(res2.status_code, 403)

    def test_registration_overbooking_prevention_waitlist_and_promotion(self):
        # Participant 1 books the sole seat
        self.client.force_login(self.part1)
        r1 = self.client.post(
            f"/api/events/{self.event.id}/register/",
            data=json.dumps({"full_name": "Part One", "email": "part1@t.io", "eligibility_confirmed": True}),
            content_type="application/json",
        )
        self.assertEqual(r1.status_code, 201)
        reg1_data = r1.json()["registration"]
        self.assertEqual(reg1_data["status"], "confirmed")

        # Duplicate registration blocked
        dup = self.client.post(
            f"/api/events/{self.event.id}/register/",
            data=json.dumps({"full_name": "Part One", "email": "part1@t.io", "eligibility_confirmed": True}),
            content_type="application/json",
        )
        self.assertEqual(dup.status_code, 400)

        # Ticket QR page & ICS download work
        self.assertEqual(self.client.get(f"/tickets/{reg1_data['code']}/").status_code, 200)
        ics = self.client.get(f"/tickets/{reg1_data['code']}/ics/")
        self.assertEqual(ics.status_code, 200)
        self.assertIn(b"BEGIN:VCALENDAR", ics.content)

        # Participant 2 hits capacity=1 -> placed on waitlist #1
        self.client.force_login(self.part2)
        r2 = self.client.post(
            f"/api/events/{self.event.id}/register/",
            data=json.dumps({"full_name": "Part Two", "email": "part2@t.io", "eligibility_confirmed": True}),
            content_type="application/json",
        )
        self.assertEqual(r2.status_code, 201)
        self.assertEqual(r2.json()["registration"]["status"], "waitlisted")
        self.assertEqual(r2.json()["registration"]["waitlist_position"], 1)

        # Participant 1 cancels -> Participant 2 automatically promoted to confirmed!
        self.client.force_login(self.part1)
        cancel_res = self.client.post(f"/api/registrations/{reg1_data['id']}/cancel/")
        self.assertEqual(cancel_res.status_code, 200)

        reg2 = Registration.objects.get(event=self.event, participant=self.part2)
        self.assertEqual(reg2.status, Registration.STATUS_CONFIRMED)
        self.assertIsNone(reg2.waitlist_position)

        # Organizer checks in Participant 2
        self.client.force_login(self.org1)
        chk = self.client.post(
            "/api/registrations/checkin/",
            data=json.dumps({"code": reg2.registration_code}),
            content_type="application/json",
        )
        self.assertEqual(chk.status_code, 200)
        reg2.refresh_from_db()
        self.assertEqual(reg2.status, Registration.STATUS_ATTENDED)

    def test_scheduling_conflict_detection_and_exports(self):
        self.client.force_login(self.org2)
        # Attempt to create an event in the same venue & overlapping time
        res = self.client.post(
            "/api/events/create/",
            data=json.dumps(
                {
                    "title": "Conflicting Venue Event",
                    "description": "This overlaps with Realtime Summit.",
                    "category_id": self.cat.id,
                    "venue_id": self.venue.id,
                    "is_online": False,
                    "start_datetime": (self.event.start_datetime + timedelta(hours=1)).isoformat(),
                    "end_datetime": (self.event.end_datetime + timedelta(hours=1)).isoformat(),
                    "capacity": 50,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 409)
        body = res.json()
        self.assertTrue(body["conflict"])
        self.assertEqual(body["conflicts"][0]["type"], "venue")
        self.assertTrue(len(body["alternatives"]) > 0)

        # Organizer 1 exports CSV and XLSX
        self.client.force_login(self.org1)
        csv_resp = self.client.get("/api/export/events/?format=csv")
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn(b"Realtime Summit", csv_resp.content)

        xlsx_resp = self.client.get("/api/export/registrations/?format=xlsx")
        self.assertEqual(xlsx_resp.status_code, 200)
        self.assertIn("spreadsheetml", xlsx_resp["Content-Type"])

    def test_theme_and_notifications_and_admin_dashboard(self):
        self.client.force_login(self.admin)
        t = self.client.post("/api/preferences/theme/", data=json.dumps({"theme": "light"}), content_type="application/json")
        self.assertEqual(t.status_code, 200)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.theme_preference, "light")

        Notification.objects.create(recipient=self.admin, title="Test", message="Body")
        m = self.client.post("/api/notifications/action/", data=json.dumps({"action": "mark_all_read"}), content_type="application/json")
        self.assertEqual(m.status_code, 200)
        self.assertEqual(m.json()["unread_count"], 0)

        adm = self.client.get("/api/dashboard/admin/data/?range=30d")
        self.assertEqual(adm.status_code, 200)
        self.assertIn("kpis", adm.json())


class WebSocketTests(TransactionTestCase):
    async def test_live_websocket_connects_and_pings(self):
        communicator = WebsocketCommunicator(application, "/ws/live/")
        connected, _ = await communicator.connect()
        self.assertTrue(connected)

        welcome = json.loads(await communicator.receive_from())
        self.assertEqual(welcome["type"], "connection_established")

        await communicator.send_to(text_data=json.dumps({"action": "ping"}))
        pong = json.loads(await communicator.receive_from())
        self.assertEqual(pong["type"], "pong")

        await communicator.disconnect()

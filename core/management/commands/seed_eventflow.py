"""Management command to populate EventFlow with realistic demo data."""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import (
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


class Command(BaseCommand):
    help = "Seed realistic users, categories, venues, speakers, events, and registrations for EventFlow."

    def handle(self, *args, **options):
        now = timezone.now().replace(minute=0, second=0, microsecond=0)

        # Users
        admin_user, _ = User.objects.get_or_create(
            username="admin",
            defaults={
                "email": "admin@eventflow.io",
                "first_name": "Sophia",
                "last_name": "Mercer",
                "role": User.ROLE_ADMIN,
                "organization": "EventFlow HQ",
                "job_title": "Platform Administrator",
                "is_staff": True,
                "is_superuser": True,
                "is_verified_organizer": True,
                "avatar_color": "#7C5CFC",
            },
        )
        admin_user.set_password("EventFlow2026!")
        admin_user.save()

        org1, _ = User.objects.get_or_create(
            username="organizer",
            defaults={
                "email": "elena@nexatech.io",
                "first_name": "Elena",
                "last_name": "Vance",
                "role": User.ROLE_ORGANIZER,
                "organization": "NexaTech Summit Group",
                "job_title": "Head of Experiences",
                "is_verified_organizer": True,
                "avatar_color": "#3997FF",
            },
        )
        org1.set_password("EventFlow2026!")
        org1.save()

        org2, _ = User.objects.get_or_create(
            username="organizer2",
            defaults={
                "email": "marcus@horizoncollective.io",
                "first_name": "Marcus",
                "last_name": "Reid",
                "role": User.ROLE_ORGANIZER,
                "organization": "Horizon Collective",
                "job_title": "Program Director",
                "is_verified_organizer": True,
                "avatar_color": "#22C55E",
            },
        )
        org2.set_password("EventFlow2026!")
        org2.save()

        part1, _ = User.objects.get_or_create(
            username="participant",
            defaults={
                "email": "aarav@cloudlabs.dev",
                "first_name": "Aarav",
                "last_name": "Sharma",
                "role": User.ROLE_PARTICIPANT,
                "organization": "CloudLabs Engineering",
                "job_title": "Senior Platform Engineer",
                "phone": "+1 415-555-0192",
                "avatar_color": "#7C5CFC",
            },
        )
        part1.set_password("EventFlow2026!")
        part1.save()

        extra_participants = []
        sample_names = [
            ("maya_lin", "Maya", "Lin", "Stripe"),
            ("liam_oconnor", "Liam", "O'Connor", "Vercel"),
            ("priya_nair", "Priya", "Nair", "Databricks"),
            ("noah_kim", "Noah", "Kim", "Linear"),
            ("claire_dubois", "Claire", "Dubois", "Figma"),
            ("daniel_okafor", "Daniel", "Okafor", "OpenAI"),
        ]
        for uname, fn, ln, org_name in sample_names:
            u, created = User.objects.get_or_create(
                username=uname,
                defaults={
                    "email": f"{uname}@example.com",
                    "first_name": fn,
                    "last_name": ln,
                    "role": User.ROLE_PARTICIPANT,
                    "organization": org_name,
                },
            )
            if created:
                u.set_password("EventFlow2026!")
                u.save()
            extra_participants.append(u)

        # Categories
        cat_specs = [
            ("Conferences", "conferences", "globe", "#7C5CFC", "Large-scale industry summits and keynotes."),
            ("Workshops", "workshops", "wrench", "#3997FF", "Hands-on technical labs and creative sessions."),
            ("Technical", "technical", "cpu", "#22C55E", "Engineering deep-dives, hackathons, and AI talks."),
            ("Seminars", "seminars", "mic", "#F59E0B", "Focused leadership briefings and roundtables."),
            ("Cultural", "cultural", "sparkles", "#EC4899", "Design showcases, arts, and community mixers."),
            ("Sports", "sports", "trophy", "#06B6D4", "Esports tournaments, wellness runs, and leagues."),
        ]
        categories = {}
        for name, slug, icon, color, desc in cat_specs:
            cat, _ = Category.objects.get_or_create(
                slug=slug,
                defaults={"name": name, "icon": icon, "color": color, "description": desc},
            )
            categories[slug] = cat

        # Venues
        venue_specs = [
            ("Apex Innovation Auditorium", "450 Mission St", "San Francisco", 500, False),
            ("Skybridge Tech Hub", "120 Broadway", "New York", 120, False),
            ("Meridian Amphitheater", "88 King St W", "Toronto", 300, False),
            ("Horizon Design Loft", "210 Congress Ave", "Austin", 80, False),
            ("EventFlow Cloud Stage", "Stream CDN", "Virtual", 1000, True),
        ]
        venues = {}
        for vname, addr, city, cap, virt in venue_specs:
            v, _ = Venue.objects.get_or_create(
                name=vname,
                defaults={"address": addr, "city": city, "capacity": cap, "is_virtual": virt},
            )
            venues[vname] = v

        # Speakers
        speaker_specs = [
            ("Dr. Hannah Chen", "VP of AI Systems", "Anthropic Research", "Distributed reasoning and agentic tooling.", org1),
            ("Julian Brooks", "Principal Design Engineer", "Chronicle Studio", "Motion systems and SaaS micro-interactions.", org1),
            ("Nadia Alvarez", "Staff Infrastructure Lead", "CloudScale", "High-throughput real-time WebSocket pipelines.", org1),
            ("Devon Patel", "Founder & CTO", "PulseGrid", "Scaling event telemetry with PostgreSQL and Redis.", org2),
            ("Sora Takahashi", "Creative Director", "Kinetix", "Interactive spatial interfaces and typography.", org2),
        ]
        speakers = []
        for sname, stitle, scomp, sbio, sorg in speaker_specs:
            sp, _ = Speaker.objects.get_or_create(
                name=sname,
                defaults={"title": stitle, "company": scomp, "bio": sbio, "organizer": sorg},
            )
            speakers.append(sp)

        if Event.objects.exists():
            self.stdout.write(self.style.SUCCESS("EventFlow database already seeded."))
            return

        # Events (carefully non-overlapping for the same organizer/venue)
        event_defs = [
            {
                "title": "Global AI Systems & Real-Time Architecture Summit 2026",
                "summary": "Flagship keynote and engineering summit exploring autonomous workflows, low-latency streaming, and enterprise AI infrastructure.",
                "description": (
                    "Join 500+ engineering leaders, architects, and builders for a full-day exploration of next-generation "
                    "distributed systems, real-time WebSocket architectures, and production AI agents.\n\n"
                    "Includes keynote sessions, live architecture reviews, and interactive Q&A panels."
                ),
                "category": categories["conferences"],
                "organizer": org1,
                "venue": venues["Apex Innovation Auditorium"],
                "start": now + timedelta(days=3, hours=10),
                "end": now + timedelta(days=3, hours=17),
                "capacity": 100,
                "is_free": False,
                "price": 149.00,
                "is_online": False,
                "status": Event.STATUS_PUBLISHED,
                "banner_theme": "aurora",
                "is_featured": True,
                "speakers": [speakers[0], speakers[2]],
                "schedule": [
                    {"time": "10:00 AM", "title": "Opening Keynote: Intelligent Event Pipelines", "speaker": "Dr. Hannah Chen", "room": "Main Stage"},
                    {"time": "12:00 PM", "title": "Scaling Django Channels & Redis Streams", "speaker": "Nadia Alvarez", "room": "Hall B"},
                    {"time": "03:00 PM", "title": "Live Architecture Clinic & Panel", "speaker": "All Speakers", "room": "Main Stage"},
                ],
                "eligibility": "Open to software engineers, technical leads, and registered university researchers.",
                "rules": "Bring a valid government or digital QR pass for check-in. Photography allowed in designated zones.",
            },
            {
                "title": "GSAP Motion Craft & SaaS Design Systems Workshop",
                "summary": "Hands-on intensive building tactile micro-interactions, accessible themes, and high-FPS UI transitions.",
                "description": (
                    "Learn how top product teams engineer calm, responsive interfaces with GSAP timelines, "
                    "CSS custom properties, and prefers-reduced-motion fallbacks."
                ),
                "category": categories["workshops"],
                "organizer": org1,
                "venue": venues["Skybridge Tech Hub"],
                "start": now + timedelta(days=5, hours=13),
                "end": now + timedelta(days=5, hours=17),
                "capacity": 45,
                "is_free": True,
                "price": 0,
                "is_online": False,
                "status": Event.STATUS_PUBLISHED,
                "banner_theme": "cyber",
                "is_featured": True,
                "speakers": [speakers[1]],
                "schedule": [
                    {"time": "01:00 PM", "title": "Design Tokens & Semantic Themes", "speaker": "Julian Brooks", "room": "Studio A"},
                    {"time": "02:45 PM", "title": "GSAP Choreographed Entrance Lab", "speaker": "Julian Brooks", "room": "Studio A"},
                ],
                "eligibility": "Basic familiarity with HTML, CSS, and modern JavaScript.",
                "rules": "Bring your laptop. Starter templates provided at check-in.",
            },
            {
                "title": "Cloud-Native Postgres & Redis Performance Lab",
                "summary": "Deep-dive virtual lab on transaction locking, atomic seat reservations, and high-concurrency caching.",
                "description": (
                    "Eliminate race conditions and overbooking in high-demand ticketing systems using PostgreSQL row locks "
                    "and Redis Pub/Sub."
                ),
                "category": categories["technical"],
                "organizer": org2,
                "venue": venues["EventFlow Cloud Stage"],
                "start": now + timedelta(days=2, hours=15),
                "end": now + timedelta(days=2, hours=18),
                "capacity": 200,
                "is_free": True,
                "price": 0,
                "is_online": True,
                "online_url": "https://stream.eventflow.io/postgres-lab",
                "status": Event.STATUS_PUBLISHED,
                "banner_theme": "emerald",
                "is_featured": True,
                "speakers": [speakers[3]],
                "schedule": [
                    {"time": "03:00 PM", "title": "Concurrency Pitfalls in Ticket Systems", "speaker": "Devon Patel", "room": "Virtual Room 1"},
                    {"time": "04:30 PM", "title": "Benchmarking Redis Channel Layers", "speaker": "Devon Patel", "room": "Virtual Room 1"},
                ],
                "eligibility": "Open to all backend developers and database administrators.",
                "rules": "Interactive Q&A moderated via live channel.",
            },
            {
                "title": "Product Leaders Roundtable: Future of Digital Gatherings",
                "summary": "Executive seminar on hybrid event engagement, community analytics, and automated scheduling.",
                "description": "An intimate leadership seminar examining conversion funnels, hybrid attendance retention, and smart venue allocation.",
                "category": categories["seminars"],
                "organizer": org2,
                "venue": venues["Horizon Design Loft"],
                "start": now + timedelta(days=7, hours=11),
                "end": now + timedelta(days=7, hours=14),
                "capacity": 30,
                "is_free": False,
                "price": 75.00,
                "is_online": False,
                "status": Event.STATUS_PUBLISHED,
                "banner_theme": "sunset",
                "is_featured": True,
                "speakers": [speakers[4]],
                "schedule": [{"time": "11:00 AM", "title": "Executive Fireside & Networking", "speaker": "Sora Takahashi", "room": "Loft Main"}],
                "eligibility": "Product managers, event directors, and founders.",
                "rules": "Chatham House Rule applies during roundtable discussions.",
            },
            {
                "title": "Interactive Typography & Digital Culture Showcase",
                "summary": "Evening exhibition celebrating generative visual art, kinetic typography, and creative coding.",
                "description": "Experience live installations, artist talks, and curated audiovisual performances from independent digital creators.",
                "category": categories["cultural"],
                "organizer": org2,
                "venue": venues["Meridian Amphitheater"],
                "start": now + timedelta(days=9, hours=18),
                "end": now + timedelta(days=9, hours=21),
                "capacity": 150,
                "is_free": True,
                "price": 0,
                "is_online": False,
                "status": Event.STATUS_PUBLISHED,
                "banner_theme": "indigo",
                "is_featured": True,
                "speakers": [speakers[4], speakers[1]],
                "schedule": [{"time": "06:00 PM", "title": "Gallery Doors & Live Projection", "speaker": "Sora Takahashi", "room": "Atrium"}],
                "eligibility": "Open to all community members aged 16+.",
                "rules": "Flash photography disabled inside projection halls.",
            },
            {
                "title": "Tech Builders 5K Sunrise Run & Wellness Meetup",
                "summary": "Community morning run followed by recovery smoothies and outdoor founder networking.",
                "description": "Start your morning energized alongside fellow engineers, designers, and operators.",
                "category": categories["sports"],
                "organizer": org1,
                "venue": venues["Meridian Amphitheater"],
                "start": now + timedelta(days=12, hours=8),
                "end": now + timedelta(days=12, hours=11),
                "capacity": 120,
                "is_free": True,
                "price": 0,
                "is_online": False,
                "status": Event.STATUS_PUBLISHED,
                "banner_theme": "emerald",
                "is_featured": True,
                "speakers": [],
                "schedule": [{"time": "08:00 AM", "title": "Warmup & 5K Start", "speaker": "EventFlow Crew", "room": "North Plaza"}],
                "eligibility": "All fitness levels welcome.",
                "rules": "Wear visible running gear; hydration stations at km 2 and finish.",
            },
            {
                "title": "Full-Stack Security & Zero-Trust APIs Clinic",
                "summary": "Practical security audit seminar covering CSRF, WebSocket auth, and server-side validation.",
                "description": "Audit real-world web applications for authorization gaps, race conditions, and session hardening.",
                "category": categories["technical"],
                "organizer": org1,
                "venue": venues["EventFlow Cloud Stage"],
                "start": now + timedelta(days=14, hours=16),
                "end": now + timedelta(days=14, hours=18),
                "capacity": 250,
                "is_free": True,
                "price": 0,
                "is_online": True,
                "status": Event.STATUS_PUBLISHED,
                "banner_theme": "cyber",
                "is_featured": False,
                "speakers": [speakers[2]],
                "schedule": [],
                "eligibility": "Web engineers and AppSec practitioners.",
                "rules": "Recordings made available to confirmed attendees.",
            },
            {
                "title": "Spring Cloud Architecture Expo (Completed Edition)",
                "summary": "Archived flagship conference with full attendance metrics and session telemetry.",
                "description": "Completed conference showcasing multi-region cloud orchestration and observability.",
                "category": categories["conferences"],
                "organizer": org1,
                "venue": venues["Apex Innovation Auditorium"],
                "start": now - timedelta(days=10, hours=10),
                "end": now - timedelta(days=10, hours=17),
                "capacity": 180,
                "is_free": False,
                "price": 99.00,
                "is_online": False,
                "status": Event.STATUS_COMPLETED,
                "banner_theme": "aurora",
                "is_featured": False,
                "speakers": [speakers[0], speakers[3]],
                "schedule": [],
                "eligibility": "Open to industry professionals.",
                "rules": "Completed event.",
            },
        ]

        created_events = []
        for edef in event_defs:
            ev = Event.objects.create(
                title=edef["title"],
                summary=edef["summary"],
                description=edef["description"],
                category=edef["category"],
                organizer=edef["organizer"],
                venue=edef["venue"],
                start_datetime=edef["start"],
                end_datetime=edef["end"],
                registration_deadline=edef["start"] - timedelta(hours=1),
                capacity=edef["capacity"],
                is_free=edef["is_free"],
                price=edef["price"],
                is_online=edef["is_online"],
                online_url=edef.get("online_url", ""),
                status=edef["status"],
                banner_theme=edef["banner_theme"],
                is_featured=edef["is_featured"],
                schedule_items=edef["schedule"],
                eligibility_requirements=edef["eligibility"],
                rules=edef["rules"],
                contact_email=edef["organizer"].email,
            )
            if edef["speakers"]:
                ev.speakers.set(edef["speakers"])
            created_events.append(ev)

        # Registrations for participant1 and sample users
        Registration.objects.create(
            event=created_events[1],
            participant=part1,
            full_name=part1.display_name,
            email=part1.email,
            phone=part1.phone,
            organization=part1.organization,
            status=Registration.STATUS_CONFIRMED,
        )
        Registration.objects.create(
            event=created_events[2],
            participant=part1,
            full_name=part1.display_name,
            email=part1.email,
            phone=part1.phone,
            organization=part1.organization,
            status=Registration.STATUS_CONFIRMED,
        )
        Registration.objects.create(
            event=created_events[7],
            participant=part1,
            full_name=part1.display_name,
            email=part1.email,
            organization=part1.organization,
            status=Registration.STATUS_ATTENDED,
            checked_in_at=now - timedelta(days=10, hours=9),
        )

        # Populate registrations across events for realistic charts & seat counts
        for idx, ev in enumerate(created_events):
            for p_idx, pu in enumerate(extra_participants):
                if (idx + p_idx) % 2 == 0:
                    st = Registration.STATUS_ATTENDED if ev.status == Event.STATUS_COMPLETED else Registration.STATUS_CONFIRMED
                    Registration.objects.create(
                        event=ev,
                        participant=pu,
                        full_name=pu.display_name,
                        email=pu.email,
                        organization=pu.organization,
                        status=st,
                        checked_in_at=ev.start_datetime if st == Registration.STATUS_ATTENDED else None,
                    )

        # Favorites, Announcements, Notifications, Security Logs
        FavoriteEvent.objects.get_or_create(user=part1, event=created_events[0])
        FavoriteEvent.objects.get_or_create(user=part1, event=created_events[4])

        Announcement.objects.create(
            event=created_events[0],
            author=org1,
            title="Keynote Doors Open 30 Minutes Early",
            message="Please have your EventFlow QR pass ready at Apex Auditorium Main Lobby starting at 9:30 AM.",
        )

        Notification.objects.create(
            recipient=part1,
            category=Notification.CAT_REGISTRATION,
            title="Registration Confirmed: GSAP Motion Craft",
            message="Your seat is reserved. Download your QR pass or add to calendar anytime.",
            link=f"/events/{created_events[1].slug}/",
        )
        Notification.objects.create(
            recipient=part1,
            category=Notification.CAT_REMINDER,
            title="Upcoming Event in 2 Days",
            message="Cloud-Native Postgres & Redis Performance Lab starts soon.",
            link=f"/events/{created_events[2].slug}/",
        )
        Notification.objects.create(
            recipient=org1,
            category=Notification.CAT_SYSTEM,
            title="Organizer Workspace Ready",
            message="All real-time attendance and scheduling channels are connected.",
            link="/dashboard/organizer/",
        )
        Notification.objects.create(
            recipient=admin_user,
            category=Notification.CAT_SYSTEM,
            title="Platform Telemetry Active",
            message="Real-time WebSocket channels and security audit logging are operational.",
            link="/dashboard/admin/",
        )

        SecurityLog.objects.create(
            actor=admin_user,
            action="system_initialized",
            target="EVENTFLOW",
            severity="info",
            details="Seeded initial platform entities and verified role permissions.",
        )

        self.stdout.write(self.style.SUCCESS("Seeded EventFlow successfully with 8 events and demo accounts."))

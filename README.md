# EVENTFLOW – Digital Event Registration & Intelligent Scheduling Platform

EVENTFLOW is a full-stack, real-time event management SaaS built with **Django**, **Django Channels (ASGI/Daphne)**, **PostgreSQL/SQLite**, **Redis/InMemory Channel Layers**, **GSAP**, **Chart.js**, and **FullCalendar.js**.

## Architecture & Directory Layout

```text
EventFlow/
├── manage.py
├── requirements.txt
├── eventflow/                 # ASGI, WSGI, settings, root URL routing
├── core/                      # Models, services, views, REST APIs, Channels consumers, tests
│   └── management/commands/seed_eventflow.py
└── frontend/
    ├── templates/             # Base, landing, auth, role dashboards, events, scheduling, analytics, tickets
    └── static/
        ├── css/               # variables, themes (dark/light), base, animations, components, dashboard, responsive
        ├── js/                # app, theme, navigation, animations, websocket, notifications, charts, tables, etc.
        ├── vendor/            # Local GSAP, ScrollTrigger, Chart.js, FullCalendar bundles
        ├── images/
        └── icons/
```

## Quick Start

1. **Activate virtual environment and install dependencies**:
   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. **Apply migrations and seed realistic demo data**:
   ```powershell
   .\.venv\Scripts\python.exe manage.py migrate
   .\.venv\Scripts\python.exe manage.py seed_eventflow
   ```
3. **Run the ASGI server (supports HTTP + WebSockets)**:
   ```powershell
   .\.venv\Scripts\daphne.exe -b 127.0.0.1 -p 8000 eventflow.asgi:application
   ```

## PostgreSQL & Redis Configuration

By default, EVENTFLOW runs with SQLite and `InMemoryChannelLayer` so it works immediately with zero external services. To use PostgreSQL and Redis in production or Docker, set:

```powershell
$env:POSTGRES_DB="eventflow"
$env:POSTGRES_USER="eventflow"
$env:POSTGRES_PASSWORD="your_password"
$env:POSTGRES_HOST="127.0.0.1"
$env:POSTGRES_PORT="5432"
$env:REDIS_URL="redis://127.0.0.1:6379/0"
```

## Demo Accounts

- **Administrator**: `admin` / `EventFlow2026!`
- **Organizer**: `organizer` / `EventFlow2026!`
- **Participant**: `participant` / `EventFlow2026!`

## Running Automated Tests

```powershell
.\.venv\Scripts\python.exe manage.py test core
```

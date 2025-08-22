# Voltmatic Energy Solutions — Solar Quotation System

A complete solar quotation management system for Voltmatic Energy Solutions, built with FastAPI, SQLAlchemy, and Tailwind CSS. It supports employee authentication, client management, site visit capture, and reports export (PDF/Excel).

## Features
- Employee authentication (signup/login) with JWT (HTTP-only cookies)
- Multi-user dashboard for managing clients
- Site visit data capture with comprehensive fields:
  - Property: property type, bedrooms, KPLC availability, roof material
  - Electrical: monthly bill, backup power, major appliances
  - Proposal: system size (kW), battery backup, installation timeline, budget range, quotation amount
  - Notes and visit date
- Client detail page showing all site visit information
- Reports with PDF and Excel export
- Clean UI with Tailwind CSS and Font Awesome

## Tech Stack
- Backend: FastAPI
- ORM: SQLAlchemy 1.3.24 (pinned for Python 3.13 compatibility)
- DB: SQLite (`voltmatic_system.db`)
- Auth: passlib[bcrypt], python-jose
- Exports: reportlab (PDF), openpyxl (Excel)
- Frontend: Tailwind CSS, Font Awesome

## Requirements
- Python 3.13
- pip
- Windows (tested), should also work on macOS/Linux

## Getting Started

1) Clone/open the project directory:
```
cd Quote1
```

2) Create and activate a virtual environment (recommended):
```
python -m venv .venv
.venv\Scripts\activate
```

3) Install dependencies:
```
pip install -r requirements.txt
```

4) Run the app:
```
python app.py
```
The app will start at: http://127.0.0.1:8000

## First-time Setup / Login
- Go to `/signup` to create the first employee account.
- Then login at `/login`. A secure HTTP-only cookie is set for your session.
- After logging in, open `/dashboard` to manage clients and site visits.

## Key URLs
- `/` — Landing page
- `/signup`, `/login`, `/logout` — Auth
- `/dashboard` — Employee dashboard
- `/clients/new` — Create client
- `/clients/{id}` — Client details + site visits
- `/clients/{id}/site-visits/new` — New site visit form
- `/reports` — Reports (with export buttons)
- `/export/pdf` — PDF export endpoint
- `/export/excel` — Excel export endpoint

## Environment Variables
These are optional; sensible defaults are set in code.
- `SECRET_KEY` — JWT encryption key (string)
- `DATABASE_URL` — Defaults to `sqlite:///./voltmatic_system.db`
- `SQLALCHEMY_SILENCE_UBER_WARNING=1` is set programmatically

To set environment variables on Windows (PowerShell):
```
$env:SECRET_KEY = "change-me"
$env:DATABASE_URL = "sqlite:///./voltmatic_system.db"
```

## Database Notes
- The app auto-creates tables on startup (`Base.metadata.create_all`).
- If models change and you see schema-related 500 errors, delete the DB to recreate it:
```
del voltmatic_system.db
python app.py
```
This will remove all data; re-create your accounts and clients.

## Troubleshooting
- 401 Unauthorized on POST (e.g., site visit submit):
  - You are not logged in. Re-login at `/login` (DB reset clears accounts).
- 500 Internal Server Error on client detail page:
  - Likely DB schema mismatch after model changes. Delete `voltmatic_system.db` and restart.
- Site visits not visible:
  - Ensure template shows fields (already wired) and you’re viewing the correct client.

## Project Structure
```
Quote1/
├─ app.py                    # FastAPI app, models, routes
├─ requirements.txt          # Dependencies
├─ voltmatic_system.db       # SQLite database (generated at runtime)
├─ templates/                # Jinja2 templates
│  ├─ landing.html
│  ├─ login.html / signup.html
│  ├─ dashboard.html
│  ├─ client_form.html
│  ├─ client_detail.html     # Shows all site visit info
│  ├─ site_visit_form.html   # Full site visit form
│  ├─ schedule_visit.html
│  ├─ reports.html
│  └─ settings.html
└─ static/                   # Static assets (if any)
```

## Security Notes
- JWT tokens stored in HTTP-only cookies (XSS protection)
- Passwords hashed with bcrypt via passlib
- Role stored as string (e.g., admin, employee, manager)

## Contributing / Extending
- Consider adding Alembic for DB migrations if schema will evolve frequently.
- Add Pydantic models for stricter request validation as needed.
- Add unit tests for critical flows (auth, client CRUD, site visit save).

## License
Private, Voltmatic Energy Solutions.

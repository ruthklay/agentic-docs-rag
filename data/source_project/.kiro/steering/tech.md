---
inclusion: always
---

# Technology Stack

## Frontend
- React 19 + TypeScript, built with Vite
- Tailwind CSS for styling
- TanStack Query for server state
- Package manager: **pnpm** (decided 2026-10-21, faster installs in CI than npm)

## Backend
- Python 3.12 + **FastAPI** (chosen over Django on 2026-10-21 because the app is API-only
  and the team wanted async support and automatic OpenAPI docs)
- SQLAlchemy 2.0 ORM + Alembic migrations
- PostgreSQL 16

## Hosting constraints
- The backend is deployed to Render on the free tier.
- **Technical constraint: the backend process must stay under 512 MB of RAM.**
  Avoid loading large libraries or caching whole tables in memory.

## Installation (local development)
1. Install Docker, Node.js 20 and pnpm, Python 3.12 and uv.
2. `docker compose up -d db` - starts PostgreSQL on port 5432.
3. Backend: `cd backend && uv sync && uv run alembic upgrade head && uv run fastapi dev app/main.py`
4. Frontend: `cd frontend && pnpm install && pnpm dev` (opens http://localhost:5173)
5. Copy `.env.example` to `.env` and fill in the values.

## Environment variables
| Name | Purpose |
|------|---------|
| `DATABASE_URL` | PostgreSQL connection string |
| `JWT_SECRET` | Secret used to sign access tokens |
| `SMTP_URL` | Outgoing mail server for notifications |
| `SENTRY_DSN` | Error reporting (optional) |

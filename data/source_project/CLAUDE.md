# CLAUDE.md

This file gives Claude Code guidance when working in the TaskNest repository.

## Commands
- Run backend tests: `cd backend && uv run pytest`
- Run frontend tests: `cd frontend && pnpm test`
- Lint: `pnpm lint` and `uv run ruff check .`
- New migration: `uv run alembic revision --autogenerate -m "<message>"`

## Conventions
- Use type hints everywhere in Python; strict mode in TypeScript.
- Every API endpoint needs a pytest test.
- Never edit an Alembic migration that was already merged to `main` - always create a new one.

## Sensitive areas - do not touch without asking
- `backend/app/auth/refresh.py` - JWT refresh token rotation. A bug here logs out every user
  or, worse, lets old refresh tokens work. Change only together with the tests in
  `tests/auth/test_refresh.py`. (marked 2026-11-10)
- `backend/app/billing/webhooks.py` - Stripe webhook handler, see `.claude/plans/billing-integration.md`.

## Constraints
- The backend runs on Render free tier: **512 MB RAM maximum**. Do not add heavy dependencies
  (no pandas, no ML libraries) to the backend.

## Memory / notes
- Decision log: `.claude/notes/decisions.md`
- Database changelog: `.claude/notes/db-changelog.md`

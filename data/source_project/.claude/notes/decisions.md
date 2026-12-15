# Decision Log

Newest entries at the bottom.

## 2026-11-05 - State management: Zustand
We use **Zustand** for client-side UI state instead of Redux Toolkit.
Reason: much less boilerplate; server state is already handled by TanStack Query.

## 2026-11-12 - Background jobs: Celery
Email notifications are sent from a Celery worker with Redis as the broker.

## 2026-11-25 - Billing provider: Stripe
The paid Team plan is billed with **Stripe** Checkout and Stripe webhooks.
Paddle was considered but Stripe has better test tooling.

## 2026-11-28 - Primary color changed to Teal
The primary color changes from Indigo `#4F46E5` to **Teal `#0F766E`**.
Reason: the indigo buttons failed WCAG AA contrast on the dark board background,
and teal matches the new logo. All `indigo-*` Tailwind classes must be replaced with `teal-*`.
This supersedes the color in `.kiro/steering/design.md`.

## 2026-12-03 - Arabic added as a UI language
Arabic is added as a third UI language (after Hebrew and English) following requests
from beta customers. Translation file: `frontend/src/i18n/ar.json`.

## 2026-12-05 - Background jobs: replace Celery with RQ
Celery workers used ~300 MB of RAM and pushed us over the **512 MB** Render limit.
We replace Celery with **RQ** (Redis Queue), which is much lighter.
This supersedes the 2026-11-12 decision.

## 2026-12-10 - Feature flags in the database
Feature flags are stored in a `feature_flags` table instead of environment variables,
so they can be switched without a redeploy.

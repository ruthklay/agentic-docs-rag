# Plan: Billing integration with Stripe

Status: in progress (updated 2026-12-11)

## Steps
1. [done] Create products and prices in Stripe (Team plan, monthly).
2. [done] `POST /api/v1/billing/checkout` creates a Checkout session.
3. [done] Webhook endpoint `POST /api/v1/billing/webhook` handles
   `checkout.session.completed` and `customer.subscription.deleted`.
4. [todo] Customer portal link in the settings page.

## New environment variables
- `STRIPE_SECRET_KEY`
- `STRIPE_WEBHOOK_SECRET`

## WARNING - sensitive code (2026-12-11)
`backend/app/billing/webhooks.py` is **highly sensitive**:
- Always verify the Stripe signature with `STRIPE_WEBHOOK_SECRET` before reading the payload.
- The handler must be idempotent - Stripe retries events. Use the event id to skip duplicates.
- Do not change it without running `tests/billing/test_webhooks.py`.
A bug here can give users a paid plan for free or cancel paying customers.

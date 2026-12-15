# Design: Task Comments

Updated: 2026-12-09

## Data model
New table **`task_comments`**:

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | primary key |
| `task_id` | UUID | FK to `tasks.id`, ON DELETE CASCADE |
| `author_id` | UUID | FK to `users.id` |
| `body` | TEXT | max 2000 chars, validated in the API |
| `created_at` | TIMESTAMPTZ | default now() |
| `deleted_at` | TIMESTAMPTZ | nullable, soft delete |

Index on `(task_id, created_at)` for listing comments of a task.

## API
- `GET /api/v1/tasks/{task_id}/comments`
- `POST /api/v1/tasks/{task_id}/comments`
- `DELETE /api/v1/comments/{comment_id}`

## Decision: no real-time updates in v1
Decided on 2026-12-09: comments are refreshed by polling every 30 seconds (TanStack Query
`refetchInterval`). WebSockets were rejected for now because of the 512 MB memory limit
of the Render free tier.

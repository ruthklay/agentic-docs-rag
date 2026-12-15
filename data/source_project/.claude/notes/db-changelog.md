# Database Changelog

Every schema change is listed here with the Alembic revision.

## 2026-10-30 - Initial schema (rev `0001_initial`)
Tables: `users` (id, email, password_hash, display_name, phone, created_at),
`projects` (id, name, owner, created_at), `tasks` (id, project_id, title, description,
status, assignee_id, created_at).

## 2026-11-18 - Due dates and priority (rev `0002_task_due_priority`)
- Added column `tasks.due_date` (DATE, nullable).
- Added column `tasks.priority` (SMALLINT, default 2; 1=high, 2=normal, 3=low).

## 2026-12-02 - User locale (rev `0003_user_locale`)
- Added column `users.locale` (VARCHAR(5), default `'he'`) - stores the preferred UI language.
- **Removed** column `users.phone` - it was never used and we do not want to store personal data we do not need.

## 2026-12-09 - Task comments (rev `0004_task_comments`)
- New table `task_comments` (see `.kiro/specs/task-comments/design.md`).
- Renamed column `projects.owner` to `projects.owner_id` and added a foreign key to `users.id`.

## 2026-12-10 - Feature flags (rev `0005_feature_flags`)
- New table `feature_flags` (key VARCHAR PRIMARY KEY, enabled BOOLEAN, updated_at TIMESTAMPTZ).

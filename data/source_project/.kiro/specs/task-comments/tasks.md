# Implementation Plan: Task Comments

- [x] 1. Create Alembic migration for the `task_comments` table (2026-12-09)
- [x] 2. Add SQLAlchemy model `TaskComment`
- [x] 3. Implement comments router with validation (max 2000 chars)
- [ ] 4. Mentions: parse `@username` and enqueue an email job
- [ ] 5. Frontend: `CommentList` and `CommentForm` components
- [ ] 6. Tests for soft delete and permissions

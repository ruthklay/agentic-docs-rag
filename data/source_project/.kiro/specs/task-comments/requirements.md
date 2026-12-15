# Requirements: Task Comments

Created: 2026-12-04

## Introduction
Team members need to discuss a task without leaving TaskNest.

## Requirements

### Requirement 1 - Add a comment
**User story:** As a team member, I want to comment on a task, so that discussion stays with the task.

Acceptance criteria:
1. WHEN a user submits a non-empty comment THEN the system SHALL save it with the author and timestamp.
2. WHEN a comment is longer than 2000 characters THEN the system SHALL reject it with a validation error.

### Requirement 2 - Mentions
1. WHEN a comment contains `@username` THEN the system SHALL notify the mentioned user by email.

### Requirement 3 - Deleting
1. WHEN the author deletes a comment THEN the system SHALL soft-delete it (keep the row, set `deleted_at`).

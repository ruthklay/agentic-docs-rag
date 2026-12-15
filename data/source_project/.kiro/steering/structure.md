---
inclusion: always
---

# Project Structure

```
tasknest/
  frontend/            React app
    src/components/    Reusable UI components
    src/pages/         Route-level pages
    src/i18n/          Translation files (he.json, en.json)
  backend/
    app/main.py        FastAPI entry point
    app/api/           Routers, one file per resource
    app/models/        SQLAlchemy models
    app/auth/          Login, JWT issuing and refresh
    migrations/        Alembic migration scripts
  docker-compose.yml
```

## Naming conventions
- React components: PascalCase files (`TaskCard.tsx`).
- Python modules: snake_case.
- Database tables: plural snake_case (`tasks`, `projects`, `users`).
- API routes: `/api/v1/<resource>` in kebab-case.

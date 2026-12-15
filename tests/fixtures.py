def item(id, title, topic, observed_at, status="active", tool="cursor", **extra):
    return {
        "id": id, "title": title, "summary": title, "topic": topic, "tags": [],
        "status": status, "observed_at": observed_at, "date_source": "text",
        "source": {"tool": tool, "file": f"{tool}.md", "anchor": "## x", "line_range": [1, 2]},
        **extra,
    }


KNOWLEDGE = {
    "schema_version": "1.0",
    "generated_at": "2026-12-15T00:00:00+00:00",
    "sources": [],
    "items": {
        "decisions": [
            item("dec-1", "Primary color Indigo", "primary-color", "2026-10-20", status="superseded", tool="kiro"),
            item("dec-2", "Primary color Teal", "primary-color", "2026-11-28", tool="claude_code"),
            item("dec-3", "Use Zustand", "state-management", "2026-11-05", tool="claude_code"),
        ],
        "rules": [
            item("rul-1", "RTL with dir attribute", "rtl", "2026-10-25", tool="kiro"),
            item("rul-2", "RTL with logical properties", "rtl", "2026-12-08"),
        ],
        "warnings": [
            item("war-1", "Billing webhook is sensitive", "billing-webhook", "2026-12-11", severity="high"),
            item("war-2", "Flaky notifications worker", "notifications", "2026-12-12", severity="medium"),
            item("war-3", "JWT refresh do not touch", "auth-refresh", "2026-11-10", severity="high", tool="claude_code"),
        ],
        "db_changes": [
            item("dbc-1", "Add tasks.due_date", "tasks-schema", "2026-11-18", table="tasks",
                 change_type="add_column", fields=["due_date"]),
            item("dbc-2", "Remove users.phone", "users-schema", "2026-12-02", table="users",
                 change_type="remove_column", fields=["phone"]),
        ],
    },
}

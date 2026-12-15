"""Querying the structured knowledge layer.

The LLM never writes code or raw queries against the data. It fills a
StructuredQuery (a small, validated query language over our schema), and
KnowledgeStore.run() executes it deterministically. This keeps queries safe,
testable and explainable.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from docs_rag.extraction.schema import ITEM_TYPES, ItemType, Severity, Status


class StructuredQuery(BaseModel):
    """A query over knowledge.json. All filters are combined with AND; empty filter = no filter."""

    item_types: list[ItemType] = Field(
        default_factory=list, description="Which item types to search. Empty = all types."
    )
    keywords: list[str] = Field(
        default_factory=list,
        description="English keywords; an item matches if ANY keyword appears in its text. "
        "Leave empty for 'list all ...' questions.",
    )
    tools: list[str] = Field(default_factory=list, description="Filter by tool: kiro, claude_code, cursor")
    severities: list[Severity] = Field(default_factory=list, description="warnings only")
    statuses: list[Status] = Field(default_factory=list, description="e.g. ['active'] for 'currently valid'")
    tables: list[str] = Field(default_factory=list, description="db_changes only: table names")
    since: Optional[date] = Field(default=None, description="Only items observed on/after this date")
    until: Optional[date] = Field(default=None, description="Only items observed on/before this date")
    latest_per_topic: bool = Field(
        default=False, description="Keep only the newest item per topic - for 'current/latest' questions"
    )
    sort: Literal["newest", "oldest"] = "newest"
    limit: Optional[int] = Field(default=None, ge=1, le=200)

    @field_validator("item_types", "keywords", "tools", "severities", "statuses", "tables", mode="before")
    @classmethod
    def _none_to_list(cls, v):
        return [] if v is None else v

    @field_validator("keywords", "tools", "tables")
    @classmethod
    def _clean(cls, values: list[str]) -> list[str]:
        return [v.strip().lower() for v in values if v and v.strip()]

    @model_validator(mode="after")
    def _check_dates(self) -> "StructuredQuery":
        if self.since and self.until and self.since > self.until:
            raise ValueError(f"since ({self.since}) is after until ({self.until})")
        return self


def _item_text(item: dict) -> str:
    parts = [
        item.get("title", ""), item.get("summary", ""), item.get("topic", ""),
        " ".join(item.get("tags", [])), item.get("rationale") or "", item.get("scope") or "",
        item.get("area") or "", item.get("table") or "", " ".join(item.get("fields", [])),
        item.get("source", {}).get("anchor", ""),
    ]
    return " ".join(parts).lower()


class KnowledgeStore:
    def __init__(self, data: dict):
        self.data = data
        self.items: list[dict] = []
        for item_type in ITEM_TYPES:
            for item in data.get("items", {}).get(item_type, []):
                self.items.append({**item, "type": item_type})

    @classmethod
    def from_file(cls, path: Path) -> "KnowledgeStore":
        if not path.exists():
            raise FileNotFoundError(f"{path} not found - run `python -m scripts.prepare` first")
        return cls(json.loads(path.read_text(encoding="utf-8")))

    def __len__(self) -> int:
        return len(self.items)

    def known_topics(self) -> list[str]:
        return sorted({i["topic"] for i in self.items})

    def run(self, q: StructuredQuery) -> list[dict]:
        results = []
        for item in self.items:
            if q.item_types and item["type"] not in q.item_types:
                continue
            if q.tools and item["source"]["tool"].lower() not in q.tools:
                continue
            if q.severities and item.get("severity") not in q.severities:
                continue
            if q.statuses and item.get("status") not in q.statuses:
                continue
            if q.tables and (item.get("table") or "").lower() not in q.tables:
                continue
            observed = date.fromisoformat(item["observed_at"][:10])
            if q.since and observed < q.since:
                continue
            if q.until and observed > q.until:
                continue
            if q.keywords:
                text = _item_text(item)
                if not any(k in text for k in q.keywords):
                    continue
            results.append(item)

        results.sort(key=lambda i: i["observed_at"], reverse=(q.sort == "newest"))

        if q.latest_per_topic:
            newest: dict[str, dict] = {}
            for item in sorted(results, key=lambda i: i["observed_at"], reverse=True):
                newest.setdefault(item["topic"], item)
            kept = set(id(i) for i in newest.values())
            results = [i for i in results if id(i) in kept]

        return results[: q.limit] if q.limit else results

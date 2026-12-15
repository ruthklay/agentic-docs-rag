"""The schema of the structured knowledge layer (knowledge.json).

Four item types are extracted from the md files:
- decisions  - technical/product decisions ("we chose X over Y")
- rules      - guidelines and conventions the tools must follow
- warnings   - sensitive areas, "do not touch", known risks
- db_changes - database schema changes (tables / columns added, removed, renamed)

All items share the same base fields (title, summary, topic, tags, status, date, source),
so questions like "what changed last week" can be answered across types.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

SCHEMA_VERSION = "1.0"

ItemType = Literal["decisions", "rules", "warnings", "db_changes"]
ITEM_TYPES: tuple[str, ...] = ("decisions", "rules", "warnings", "db_changes")
Status = Literal["active", "superseded", "proposed"]
Severity = Literal["low", "medium", "high"]
ChangeType = Literal[
    "add_table", "drop_table", "add_column", "remove_column", "rename_column", "modify_column", "other"
]


# ------------------------------------------------ stored knowledge base ---


class SourceRef(BaseModel):
    tool: str
    file: str
    anchor: str = Field(description="Heading of the section the item was found in")
    line_range: tuple[int, int]


class BaseItem(BaseModel):
    id: str
    title: str
    summary: str
    topic: str = Field(description="Short normalized subject key, e.g. 'rtl', 'primary-color'")
    tags: list[str] = []
    status: Status = "active"
    observed_at: str = Field(description="ISO date (YYYY-MM-DD) the item was written/decided")
    date_source: Literal["text", "file_mtime"] = "text"
    source: SourceRef


class Decision(BaseItem):
    rationale: Optional[str] = None


class Rule(BaseItem):
    scope: Optional[str] = Field(default=None, description="frontend / backend / db / testing / general ...")


class Warning(BaseItem):
    area: Optional[str] = None
    severity: Severity = "medium"


class DbChange(BaseItem):
    table: Optional[str] = None
    change_type: ChangeType = "other"
    fields: list[str] = []


ITEM_MODELS: dict[str, type[BaseItem]] = {
    "decisions": Decision,
    "rules": Rule,
    "warnings": Warning,
    "db_changes": DbChange,
}


class SourceFileInfo(BaseModel):
    path: str
    last_modified: str
    hash: str


class ToolSources(BaseModel):
    tool: str
    root_path: str
    files: list[SourceFileInfo] = []


class KnowledgeBase(BaseModel):
    schema_version: str = SCHEMA_VERSION
    generated_at: str
    sources: list[ToolSources] = []
    items: dict[str, list[dict]] = Field(default_factory=lambda: {t: [] for t in ITEM_TYPES})


# ---------------------------------------- what the LLM is asked to return ---


class ExtractedItem(BaseModel):
    """One item found by the LLM in a file. A flat model is easier for the LLM than a union."""

    kind: Literal["decision", "rule", "warning", "db_change"]
    title: str = Field(description="Short title, max ~8 words")
    summary: str = Field(description="One or two sentences with the concrete details (names, values)")
    topic: str = Field(description="Short lowercase kebab-case subject key shared by items about the same thing, e.g. 'primary-color', 'rtl', 'background-jobs', 'ui-languages'")
    tags: list[str] = Field(default_factory=list, description="2-5 lowercase tags, e.g. ['ui', 'design']")
    status: Status = Field(default="active", description="'superseded' if the text says it was replaced by something newer")
    date: Optional[str] = Field(default=None, description="YYYY-MM-DD if a date for this item appears in the text (also in the heading above it), else null")
    line_start: int = Field(description="First line number of the evidence")
    line_end: int = Field(description="Last line number of the evidence")
    rationale: Optional[str] = Field(default=None, description="decision only: why it was decided")
    scope: Optional[str] = Field(default=None, description="rule only: frontend/backend/db/testing/general")
    area: Optional[str] = Field(default=None, description="warning only: affected component or file")
    severity: Optional[Severity] = Field(default=None, description="warning only")
    table: Optional[str] = Field(default=None, description="db_change only: table name")
    change_type: Optional[ChangeType] = Field(default=None, description="db_change only")
    fields: list[str] = Field(default_factory=list, description="db_change only: affected column names")

    @field_validator("tags", "fields", mode="before")
    @classmethod
    def _none_to_list(cls, v):
        return [] if v is None else v


class FileExtraction(BaseModel):
    """All items found in one documentation file."""

    items: list[ExtractedItem] = Field(default_factory=list)


KIND_TO_TYPE = {"decision": "decisions", "rule": "rules", "warning": "warnings", "db_change": "db_changes"}

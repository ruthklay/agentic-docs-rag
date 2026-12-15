"""Structured Data Extraction: md files -> knowledge.json.

Each file is sent once to the LLM, with line numbers, and the LLM fills the
FileExtraction pydantic model (llm.structured_predict uses Cohere tool calling).
The code then adds what the LLM should not guess: ids, the source reference,
the section heading (from the line number) and a date fallback.

Extraction is incremental: a file whose hash did not change keeps its items.
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone

from llama_index.core import PromptTemplate

from docs_rag.config import get_llm, settings
from docs_rag.extraction.schema import (
    ITEM_MODELS,
    ITEM_TYPES,
    KIND_TO_TYPE,
    ExtractedItem,
    FileExtraction,
    KnowledgeBase,
    SourceFileInfo,
    SourceRef,
    ToolSources,
)
from docs_rag.sources import SourceFile, discover_files

EXTRACTION_PROMPT = PromptTemplate(
    "You extract structured knowledge from documentation that an AI coding tool ({tool})\n"
    "keeps about a software project. File: {file}\n\n"
    "Find every item of these kinds:\n"
    "- decision: a technical or product choice that was made (stack, library, provider, design value, language...).\n"
    "- rule: a guideline/convention that must be followed (coding rules, RTL rules, testing rules, constraints).\n"
    "- warning: a sensitive / risky / 'do not touch' area or a known problem.\n"
    "- db_change: a change to the database schema (table or column added, removed, renamed, modified).\n"
    "  Create one db_change per table per change.\n\n"
    "Guidelines:\n"
    "- Only extract what the text really says. Keep concrete values (names, colors, numbers).\n"
    "- A dated heading (e.g. '## 2026-11-28 - ...') applies to everything under it.\n"
    "- If the text says something replaces or supersedes an older item, the older one is 'superseded'.\n"
    "- Use the line numbers shown at the start of each line for line_start / line_end.\n"
    "- A file with nothing relevant returns an empty list.\n"
    "{hint}\n"
    "File content (line number | text):\n{numbered_text}\n"
)

DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")


def number_lines(text: str) -> str:
    return "\n".join(f"{i:>4} | {line}" for i, line in enumerate(text.splitlines(), start=1))


def heading_for_line(lines: list[str], line_no: int) -> str:
    """The closest markdown heading at or above `line_no` (1-based)."""
    in_code = False
    heading = ""
    for i, line in enumerate(lines[: max(line_no, 1)], start=1):
        if line.strip().startswith("```"):
            in_code = not in_code
        elif not in_code and line.lstrip().startswith("#"):
            heading = line.strip()
    return heading


def resolve_date(item: ExtractedItem, lines: list[str], file_mtime: str) -> tuple[str, str]:
    """Date from the LLM -> date in the item's lines/heading -> file modification time."""
    if item.date and DATE_RE.fullmatch(item.date.strip()):
        return item.date.strip(), "text"
    start = max(item.line_start, 1)
    window = lines[start - 1 : max(item.line_end, start)] + [heading_for_line(lines, start)]
    for line in window:
        m = DATE_RE.search(line)
        if m:
            return m.group(1), "text"
    return file_mtime[:10], "file_mtime"


def to_stored_item(item: ExtractedItem, src: SourceFile, lines: list[str], seq: int) -> tuple[str, dict]:
    item_type = KIND_TO_TYPE[item.kind]
    n = len(lines)
    start = min(max(item.line_start, 1), n or 1)
    end = min(max(item.line_end, start), n or 1)
    observed_at, date_source = resolve_date(item, lines, src.last_modified)
    data = {
        "id": f"{item_type[:3]}-{src.doc_key[:8]}-{seq:03d}",
        "title": item.title.strip(),
        "summary": item.summary.strip(),
        "topic": item.topic.strip().lower(),
        "tags": [t.lower() for t in item.tags],
        "status": item.status,
        "observed_at": observed_at,
        "date_source": date_source,
        "source": SourceRef(
            tool=src.tool, file=src.rel_path, anchor=heading_for_line(lines, start), line_range=(start, end)
        ),
    }
    if item_type == "decisions":
        data["rationale"] = item.rationale
    elif item_type == "rules":
        data["scope"] = item.scope
    elif item_type == "warnings":
        data["area"] = item.area
        data["severity"] = item.severity or "medium"
    elif item_type == "db_changes":
        data["table"] = item.table
        data["change_type"] = item.change_type or "other"
        data["fields"] = item.fields
    model = ITEM_MODELS[item_type](**data)  # validates the item against the schema
    return item_type, model.model_dump(mode="json")


def extract_file(src: SourceFile, retries: int = 3) -> dict[str, list[dict]] | None:
    """Items found in one file, or None if the LLM failed (the file is retried on next sync)."""
    text = src.path.read_text(encoding="utf-8")
    lines = text.splitlines()
    result: dict[str, list[dict]] = {t: [] for t in ITEM_TYPES}
    if not text.strip():
        return result

    hint = ""
    for attempt in range(1, retries + 1):
        try:
            extraction: FileExtraction = get_llm().structured_predict(
                FileExtraction,
                EXTRACTION_PROMPT,
                tool=src.tool,
                file=src.rel_path,
                numbered_text=number_lines(text),
                hint=hint,
            )
            break
        except Exception as exc:  # rate limits / malformed tool call
            if attempt == retries:
                print(f"[extract] FAILED {src.rel_path}: {str(exc).splitlines()[0][:200]}")
                return None
            # Tell the LLM what went wrong, so the next attempt is not identical.
            hint = (
                "IMPORTANT: your previous answer was rejected: "
                f"{str(exc).splitlines()[0][:300]}. Return strictly valid JSON; inside string "
                "values use single quotes instead of double quotes.\n"
            )
            wait = 5 * attempt
            print(f"[extract] retry {attempt} for {src.rel_path} in {wait}s ({type(exc).__name__})")
            time.sleep(wait)

    for seq, item in enumerate(extraction.items, start=1):
        try:
            item_type, stored = to_stored_item(item, src, lines, seq)
            result[item_type].append(stored)
        except Exception as exc:
            print(f"[extract] skipped invalid item in {src.rel_path}: {exc}")
    return result


def _display_root() -> str:
    """The source folder relative to the project (no personal absolute paths in the JSON)."""
    from docs_rag.config import PROJECT_ROOT

    try:
        return settings.source_dir.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return settings.source_dir.name


def load_knowledge() -> dict | None:
    if settings.knowledge_path.exists():
        return json.loads(settings.knowledge_path.read_text(encoding="utf-8"))
    return None


def sync_knowledge(full: bool = False) -> dict:
    """Extract items from new/changed files and write knowledge.json."""
    files = discover_files(settings.source_dir)
    old = None if full else load_knowledge()

    old_hashes: dict[str, str] = {}
    old_items_by_file: dict[str, dict[str, list[dict]]] = {}
    if old:
        for tool_src in old.get("sources", []):
            for f in tool_src["files"]:
                old_hashes[f["path"]] = f["hash"]
        for item_type, items in old.get("items", {}).items():
            for it in items:
                old_items_by_file.setdefault(it["source"]["file"], {t: [] for t in ITEM_TYPES})
                old_items_by_file[it["source"]["file"]].setdefault(item_type, []).append(it)

    items: dict[str, list[dict]] = {t: [] for t in ITEM_TYPES}
    extracted = reused = 0
    failed: set[str] = set()
    for src in files:
        if old_hashes.get(src.rel_path) == src.sha256 and src.rel_path in old_items_by_file:
            per_file = old_items_by_file[src.rel_path]
            reused += 1
        elif old_hashes.get(src.rel_path) == src.sha256:
            per_file = {t: [] for t in ITEM_TYPES}  # unchanged file that had no items
            reused += 1
        else:
            print(f"[extract] {src.tool}: {src.rel_path}")
            per_file = extract_file(src)
            extracted += 1
            if per_file is None:
                failed.add(src.rel_path)
                per_file = {t: [] for t in ITEM_TYPES}
        for t in ITEM_TYPES:
            items[t].extend(per_file.get(t, []))

    by_tool: dict[str, ToolSources] = {}
    for src in files:
        by_tool.setdefault(src.tool, ToolSources(tool=src.tool, root_path=_display_root()))
        by_tool[src.tool].files.append(
            SourceFileInfo(
                path=src.rel_path,
                last_modified=src.last_modified,
                hash="failed" if src.rel_path in failed else src.sha256,
            )
        )

    kb = KnowledgeBase(
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        sources=list(by_tool.values()),
        items=items,
    )
    data = kb.model_dump(mode="json")
    settings.knowledge_path.parent.mkdir(parents=True, exist_ok=True)
    settings.knowledge_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    counts = ", ".join(f"{t}={len(v)}" for t, v in items.items())
    print(f"[extract] extracted={extracted} reused={reused} failed={len(failed)} -> {counts}")
    return data

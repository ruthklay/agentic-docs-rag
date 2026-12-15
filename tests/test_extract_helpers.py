from docs_rag.config import settings
from docs_rag.extraction.extract import heading_for_line, number_lines, resolve_date, to_stored_item
from docs_rag.extraction.schema import ExtractedItem
from docs_rag.sources import discover_files

LINES = [
    "# Decision Log",          # 1
    "",                        # 2
    "## 2026-11-28 - Color",   # 3
    "Primary is teal.",        # 4
    "```",                     # 5
    "# not a heading",         # 6
    "```",                     # 7
]


def make(**kw):
    base = dict(kind="decision", title="t", summary="s", topic="Primary-Color", line_start=4, line_end=4)
    return ExtractedItem(**{**base, **kw})


def test_number_lines():
    assert number_lines("a\nb").splitlines() == ["   1 | a", "   2 | b"]


def test_heading_for_line_ignores_code_blocks():
    assert heading_for_line(LINES, 4) == "## 2026-11-28 - Color"
    assert heading_for_line(LINES, 7) == "## 2026-11-28 - Color"


def test_resolve_date_priority():
    assert resolve_date(make(date="2026-01-02"), LINES, "2026-12-01T00:00:00") == ("2026-01-02", "text")
    assert resolve_date(make(), LINES, "2026-12-01T00:00:00") == ("2026-11-28", "text")  # from heading
    assert resolve_date(make(line_start=1, line_end=1), LINES, "2026-12-01T00:00:00") == ("2026-12-01", "file_mtime")


def test_to_stored_item_validates_and_clamps():
    src = discover_files(settings.source_dir)[0]
    item_type, stored = to_stored_item(make(line_end=999), src, LINES, 1)
    assert item_type == "decisions"
    assert stored["topic"] == "primary-color"
    assert stored["source"]["line_range"] == [4, 7]
    assert stored["source"]["tool"] == src.tool

"""Discovering the markdown files that each Agentic Coding tool keeps.

Every tool stores its documentation in its own place and format.
TOOL_PATTERNS maps a tool name to the glob patterns of its files,
relative to the root of the project being analysed.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

TOOL_PATTERNS: dict[str, list[str]] = {
    "kiro": [".kiro/**/*.md"],
    "claude_code": ["CLAUDE.md", "**/CLAUDE.md", ".claude/**/*.md"],
    "cursor": [".cursor/**/*.mdc", ".cursor/**/*.md", ".cursorrules"],
    "copilot": [".github/copilot-instructions.md", ".github/instructions/**/*.md"],
    "generic_agents": ["AGENTS.md"],
}

IGNORED_DIRS = {"node_modules", ".git", ".venv", "venv", "dist", "build"}


@dataclass(frozen=True)
class SourceFile:
    tool: str
    path: Path          # absolute path
    rel_path: str       # path relative to the project root, with forward slashes
    sha256: str
    last_modified: str  # ISO-8601, UTC

    @property
    def doc_key(self) -> str:
        """Short ASCII key used as the prefix of the vector ids of this file."""
        return hashlib.sha1(self.rel_path.encode("utf-8")).hexdigest()[:16]


def file_sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def discover_files(root: Path) -> list[SourceFile]:
    """Return every documentation file under `root`, tagged with the tool that owns it."""
    root = root.resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Source project folder not found: {root}")

    found: dict[Path, SourceFile] = {}
    for tool, patterns in TOOL_PATTERNS.items():
        for pattern in patterns:
            for path in root.glob(pattern):
                if not path.is_file() or path in found:
                    continue
                if IGNORED_DIRS.intersection(path.relative_to(root).parts):
                    continue
                mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
                found[path] = SourceFile(
                    tool=tool,
                    path=path,
                    rel_path=path.relative_to(root).as_posix(),
                    sha256=file_sha256(path),
                    last_modified=mtime.isoformat(timespec="seconds"),
                )
    return sorted(found.values(), key=lambda f: f.rel_path)

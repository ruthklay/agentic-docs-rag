"""Data preparation: index the md files in Pinecone and extract structured knowledge.

    python -m scripts.prepare            # incremental (only new/changed files)
    python -m scripts.prepare --full     # rebuild everything
    python -m scripts.prepare --only index|extract
"""

from __future__ import annotations

import argparse

from docs_rag.config import settings
from docs_rag.extraction.extract import sync_knowledge
from docs_rag.indexing import sync_index
from docs_rag.sources import discover_files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--full", action="store_true", help="rebuild from scratch")
    parser.add_argument("--only", choices=["index", "extract"], help="run only one stage")
    args = parser.parse_args()

    files = discover_files(settings.source_dir)
    print(f"Source project: {settings.source_dir}")
    for f in files:
        print(f"  {f.tool:<12} {f.rel_path}")

    if args.only in (None, "index"):
        sync_index(full=args.full)
    if args.only in (None, "extract"):
        sync_knowledge(full=args.full)
    print("Done.")


if __name__ == "__main__":
    main()

"""Ask a question from the terminal through the workflow.

    python -m scripts.ask "What is the primary color?"
"""

from __future__ import annotations

import asyncio
import json
import sys

from docs_rag.workflow import DocsRAGWorkflow
from docs_rag.workflow.events import ProgressEvent


async def run(question: str) -> None:
    handler = DocsRAGWorkflow().run(question=question)
    async for ev in handler.stream_events():
        if isinstance(ev, ProgressEvent):
            print(f"  -> {ev.message}")
    result = await handler
    print("\n" + result["answer"])
    print(f"\n[route: {result['route']}] {result['route_reason']}")
    for s in result["sources"]:
        print("  - " + json.dumps(s, ensure_ascii=False))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(run(" ".join(sys.argv[1:]) or "How do I install the project?"))

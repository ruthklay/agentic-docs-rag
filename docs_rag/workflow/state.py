"""State: what the whole run needs to remember, across steps and loops."""

from __future__ import annotations

from pydantic import BaseModel, Field


class RAGState(BaseModel):
    question: str = ""
    route: str = ""                 # "semantic" or "structured" - the router's choice
    route_reason: str = ""
    search_attempts: int = 0        # protects against endless rewrite loops
    tried_semantic: bool = False
    tried_structured: bool = False
    trace: list[str] = Field(default_factory=list)  # human-readable path through the workflow

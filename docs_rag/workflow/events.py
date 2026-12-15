"""Events: the messages passed between steps. Each event carries only what the next step needs."""

from __future__ import annotations

from llama_index.core.schema import NodeWithScore
from llama_index.core.workflow import Event


class QuestionValidated(Event):
    question: str


class SemanticSearchEvent(Event):
    search_query: str  # may differ from the question after a rewrite


class NodesRetrieved(Event):
    search_query: str
    nodes: list[NodeWithScore]


class LowConfidenceEvent(Event):
    search_query: str
    confidence: float


class ContextReady(Event):
    nodes: list[NodeWithScore]
    confidence: float
    low_confidence: bool = False


class StructuredQueryEvent(Event):
    pass  # the question itself is in the state


class StructuredQueryReady(Event):
    query: dict  # a validated StructuredQuery, serialized


class StructuredResultsEvent(Event):
    query: dict
    results: list[dict]


class ProgressEvent(Event):
    """Written to the event stream so the UI can show what the workflow is doing."""

    message: str

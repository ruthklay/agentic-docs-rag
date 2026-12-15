"""Runs the real workflow with fake components - checks routing and fallbacks."""

from types import SimpleNamespace

import pytest
from llama_index.core.llms import MockLLM
from llama_index.core.schema import NodeWithScore, TextNode

from docs_rag.structured.store import KnowledgeStore, StructuredQuery
from docs_rag.workflow import DocsRAGWorkflow
from tests.fixtures import KNOWLEDGE


class FakeRetriever:
    """Returns a different score per call, to simulate low / good results."""

    def __init__(self, scores_per_call):
        self.scores_per_call = list(scores_per_call)
        self.queries = []

    async def aretrieve(self, bundle):
        self.queries.append(bundle.query_str)
        scores = self.scores_per_call.pop(0) if self.scores_per_call else []
        return [
            NodeWithScore(
                node=TextNode(text=f"chunk {i}", metadata={"tool": "kiro", "file": "x.md", "line_start": 1, "line_end": 2}),
                score=s,
            )
            for i, s in enumerate(scores)
        ]


class FakeSelector:
    def __init__(self, index):
        self.index = index

    async def aselect(self, choices, query):
        return SimpleNamespace(selections=[SimpleNamespace(index=self.index, reason="test")])


def make_query_generator(query):
    async def gen(question, topics):
        return query
    return gen


def build(retriever=None, route=0, query=None, store=True):
    return DocsRAGWorkflow(
        retriever=retriever or FakeRetriever([[0.9]]),
        postprocessors=[],
        llm=MockLLM(max_tokens=20),
        store=KnowledgeStore(KNOWLEDGE) if store else None,
        selector=FakeSelector(route),
        query_generator=make_query_generator(query or StructuredQuery()),
        min_score=0.5,
        max_attempts=2,
        timeout=30,
    )


async def test_empty_question_stops_early():
    retriever = FakeRetriever([[0.9]])
    result = await build(retriever).run(question="   ")
    assert "ריקה" in result["answer"]
    assert retriever.queries == []  # never searched


async def test_semantic_path_good_results():
    result = await build(FakeRetriever([[0.9, 0.4]])).run(question="How to install?")
    assert result["route"] == "semantic"
    assert len(result["sources"]) == 2
    assert result["answer"]


async def test_low_confidence_triggers_rewrite_and_second_search():
    retriever = FakeRetriever([[0.2], [0.8]])
    result = await build(retriever).run(question="What is the primary color?")
    assert len(retriever.queries) == 2
    assert retriever.queries[0] == "What is the primary color?"
    assert retriever.queries[1] != retriever.queries[0]
    assert not result["answer"].startswith("⚠️")


async def test_low_confidence_after_all_attempts_answers_with_warning():
    result = await build(FakeRetriever([[0.2], [0.3]])).run(question="Something vague?")
    assert result["answer"].startswith("⚠️")


async def test_structured_route():
    q = StructuredQuery(item_types=["warnings"], severities=["high"])
    result = await build(route=1, query=q).run(question="List all high severity warnings")
    assert result["route"] == "structured"
    assert result["item_count"] == 2
    assert {s["file"] for s in result["sources"]} == {"cursor.md", "claude_code.md"}


async def test_structured_without_results_falls_back_to_semantic():
    retriever = FakeRetriever([[0.9]])
    q = StructuredQuery(keywords=["no-such-thing"])
    result = await build(retriever, route=1, query=q).run(question="Latest rule about kubernetes?")
    assert retriever.queries == ["Latest rule about kubernetes?"]
    assert any("סמנטי" in t for t in result["trace"])


async def test_semantic_empty_falls_back_to_structured():
    retriever = FakeRetriever([[], []])
    q = StructuredQuery(item_types=["db_changes"])
    result = await build(retriever, route=0, query=q).run(question="Which DB fields changed?")
    assert result["item_count"] == 2


async def test_no_knowledge_file_means_semantic_only():
    selector_never_called = FakeSelector(1)
    wf = build(store=False)
    wf._selector = selector_never_called  # injected directly
    result = await wf.run(question="What languages are supported?")
    assert result["route"] == "semantic"


async def test_default_workflow_does_not_touch_services_before_needed():
    # Regression: workflow validation inspects all members, so lazy components
    # must not be properties (that would connect to Pinecone at startup).
    result = await DocsRAGWorkflow(timeout=30).run(question="")
    assert "ריקה" in result["answer"]

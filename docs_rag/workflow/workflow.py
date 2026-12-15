"""The event-driven RAG workflow (phases B + C).

    StartEvent
       |
    validate_input ------------------------------> StopEvent (invalid question)
       | QuestionValidated
    route (LLM selector) ---------------------------+
       | SemanticSearchEvent                        | StructuredQueryEvent
    retrieve                                     generate_structured_query (LLM)
       | NodesRetrieved                             | StructuredQueryReady
    evaluate_retrieval (no LLM)                  run_structured_query (no LLM)
       | ContextReady   | LowConfidenceEvent        | StructuredResultsEvent
    synthesize (LLM)  rewrite_query (LLM)        answer_from_structured (LLM)
       |                 -> SemanticSearchEvent     |
    StopEvent                                    StopEvent

Fallbacks between the two paths:
- structured query fails / returns nothing  -> SemanticSearchEvent
- semantic search finds nothing at all      -> StructuredQueryEvent

All heavy components (retriever, LLM, store...) are injectable, so tests can run
the real workflow logic with fakes and without any API key.
"""

from __future__ import annotations

import json
from typing import Any, Awaitable, Callable

from llama_index.core import get_response_synthesizer
from llama_index.core.llms import ChatMessage
from llama_index.core.schema import NodeWithScore, QueryBundle
from llama_index.core.tools import ToolMetadata
from llama_index.core.workflow import Context, StartEvent, StopEvent, Workflow, step

from docs_rag.config import settings
from docs_rag.prompts import QA_PROMPT, REWRITE_PROMPT
from docs_rag.structured.store import KnowledgeStore, StructuredQuery
from docs_rag.workflow.events import (
    ContextReady,
    LowConfidenceEvent,
    NodesRetrieved,
    ProgressEvent,
    QuestionValidated,
    SemanticSearchEvent,
    StructuredQueryEvent,
    StructuredQueryReady,
    StructuredResultsEvent,
)
from docs_rag.workflow.state import RAGState
from docs_rag.workflow.validation import assess_retrieval, next_step_after_retrieval, validate_question

ROUTE_CHOICES = [
    ToolMetadata(
        name="semantic_search",
        description=(
            "Semantic search over the documentation text. Best for 'how / what / why' questions "
            "about a specific subject: how to install, what the primary color is, which languages "
            "are supported, what a component does, explanations and details."
        ),
    ),
    ToolMetadata(
        name="structured_query",
        description=(
            "Query over a structured list of extracted items (decisions, rules, warnings, "
            "database schema changes), each with a date, status and source. Best for questions that "
            "need a COMPLETE LIST ('list all decisions', 'which fields were added or removed'), "
            "the LATEST / currently valid version of a rule or decision, or a TIME RANGE "
            "('in the last week', 'this month', 'since November')."
        ),
    ),
]

STRUCTURED_ANSWER_PROMPT = (
    "You answer a question about a software project using items extracted from the documentation\n"
    "that AI coding tools keep. The items below are the COMPLETE result of a database query,\n"
    "so you can rely on them for full lists. Today is {today}.\n\n"
    "Question: {question}\n\n"
    "Query that was run: {query}\n\n"
    "Items ({count}):\n{items}\n\n"
    "Rules:\n"
    "- Answer in the same language as the question.\n"
    "- Use all relevant items; for lists, list every relevant item.\n"
    "- Mention the date and the source (tool: file) of each item.\n"
    "- If an item is 'superseded', say it is no longer valid and what replaced it (if listed).\n"
    "- Do not add facts that are not in the items.\n"
)

NO_ANSWER = (
    "לא מצאתי מידע רלוונטי בתיעוד של כלי הקידוד כדי לענות על השאלה. "
    "נסי לנסח אותה אחרת או לשאול על נושא ספציפי יותר."
)


_AUTO = object()  # "load knowledge.json from disk"


class DocsRAGWorkflow(Workflow):
    def __init__(
        self,
        *,
        retriever: Any = None,
        postprocessors: list | None = None,
        llm: Any = None,
        store: KnowledgeStore | None | object = _AUTO,
        selector: Any = None,
        query_generator: Callable[[str, list[str]], Awaitable[StructuredQuery]] | None = None,
        min_score: float | None = None,
        max_attempts: int | None = None,
        timeout: float = 180,
        **kwargs: Any,
    ):
        super().__init__(timeout=timeout, **kwargs)
        self._retriever = retriever
        self._postprocessors = postprocessors
        self._llm = llm
        # store=None turns the structured path off; the default loads knowledge.json lazily.
        self._store = None if store is _AUTO else store
        self._store_loaded = store is not _AUTO
        self._selector = selector
        self._query_generator = query_generator
        self._min_score = min_score
        self.max_attempts = max_attempts or settings.max_search_attempts

    # ---------------------------------------------------- lazy components --

    def get_llm(self):
        if self._llm is None:
            from docs_rag.config import get_llm

            self._llm = get_llm()
        return self._llm

    def get_retriever(self):
        if self._retriever is None:
            from docs_rag.indexing import load_index

            self._retriever = load_index().as_retriever(similarity_top_k=settings.similarity_top_k)
        return self._retriever

    def get_postprocessors(self) -> list:
        if self._postprocessors is None:
            from docs_rag.mvp import build_postprocessors

            self._postprocessors = build_postprocessors()
        return self._postprocessors

    def get_min_score(self) -> float:
        if self._min_score is not None:
            return self._min_score
        return settings.min_rerank_score if settings.use_rerank else settings.min_vector_score

    def get_store(self) -> KnowledgeStore | None:
        if not self._store_loaded:
            self._store_loaded = True
            try:
                self._store = KnowledgeStore.from_file(settings.knowledge_path)
            except FileNotFoundError:
                self._store = None
        return self._store

    def get_selector(self):
        if self._selector is None:
            from llama_index.core.selectors import LLMSingleSelector

            self._selector = LLMSingleSelector.from_defaults(llm=self.get_llm())
        return self._selector

    def get_structured_available(self) -> bool:
        return self.get_store() is not None and len(self.get_store()) > 0

    # ------------------------------------------------------------ helpers --

    @staticmethod
    async def _log(ctx: Context[RAGState], message: str) -> None:
        async with ctx.store.edit_state() as state:
            state.trace.append(message)
        ctx.write_event_to_stream(ProgressEvent(message=message))

    @staticmethod
    async def _finish(ctx: Context[RAGState], answer: str, sources: list[dict], **extra: Any) -> StopEvent:
        state = await ctx.store.get_state()
        # The LLM sometimes emits a broken character between Hebrew and English words.
        answer = answer.replace("\ufffd", "")
        return StopEvent(
            result={
                "answer": answer,
                "route": state.route,
                "route_reason": state.route_reason,
                "sources": sources,
                "trace": state.trace,
                **extra,
            }
        )

    # -------------------------------------------------------------- steps --

    @step
    async def validate_input(self, ctx: Context[RAGState], ev: StartEvent) -> QuestionValidated | StopEvent:
        """Sanity check: no LLM call is needed to reject an empty or meaningless question."""
        question = ev.get("question", "")
        ok, error = validate_question(question)
        if not ok:
            await self._log(ctx, f"קלט לא תקין: {error}")
            return await self._finish(ctx, error, [])
        async with ctx.store.edit_state() as state:
            state.question = question.strip()
        return QuestionValidated(question=question.strip())

    @step
    async def route(self, ctx: Context[RAGState], ev: QuestionValidated) -> SemanticSearchEvent | StructuredQueryEvent:
        """Router: an LLM selector decides between semantic search and the structured data."""
        if not self.get_structured_available():
            route, reason = "semantic", "אין נתונים מובנים (knowledge.json) - חיפוש סמנטי בלבד"
        else:
            try:
                result = await self.get_selector().aselect(ROUTE_CHOICES, QueryBundle(ev.question))
                choice = result.selections[0]
                route = "structured" if ROUTE_CHOICES[choice.index].name == "structured_query" else "semantic"
                reason = choice.reason
            except Exception as exc:  # a router failure must not break the answer
                route, reason = "semantic", f"הניתוב נכשל ({type(exc).__name__}) - ברירת מחדל: חיפוש סמנטי"

        async with ctx.store.edit_state() as state:
            state.route, state.route_reason = route, reason
        await self._log(ctx, f"ניתוב: {route}")
        if route == "structured":
            return StructuredQueryEvent()
        return SemanticSearchEvent(search_query=ev.question)

    # ---- semantic path ----

    @step
    async def retrieve(self, ctx: Context[RAGState], ev: SemanticSearchEvent) -> NodesRetrieved:
        """Vector search in Pinecone + postprocessing (similarity cutoff, Cohere rerank)."""
        async with ctx.store.edit_state() as state:
            state.search_attempts += 1
            state.tried_semantic = True
            attempt = state.search_attempts
        await self._log(ctx, f"חיפוש סמנטי (ניסיון {attempt}): {ev.search_query}")

        bundle = QueryBundle(ev.search_query)
        nodes: list[NodeWithScore] = await self.get_retriever().aretrieve(bundle)
        for pp in self.get_postprocessors():
            if not nodes:
                break
            nodes = await pp.apostprocess_nodes(nodes, query_bundle=bundle)
        return NodesRetrieved(search_query=ev.search_query, nodes=nodes)

    @step
    async def evaluate_retrieval(
        self, ctx: Context[RAGState], ev: NodesRetrieved
    ) -> ContextReady | LowConfidenceEvent | StructuredQueryEvent | StopEvent:
        """Validation that routes the flow: is the context good enough, or search again?"""
        state = await ctx.store.get_state()
        assessment = assess_retrieval([n.score for n in ev.nodes], self.get_min_score())
        decision = next_step_after_retrieval(
            assessment,
            attempts=state.search_attempts,
            max_attempts=self.max_attempts,
            structured_available=self.get_structured_available(),
            tried_structured=state.tried_structured,
        )
        await self._log(
            ctx, f"הערכת תוצאות: {assessment.status} (confidence={assessment.confidence:.2f}) -> {decision}"
        )
        if decision == "answer":
            return ContextReady(nodes=ev.nodes, confidence=assessment.confidence)
        if decision == "answer_low_confidence":
            return ContextReady(nodes=ev.nodes, confidence=assessment.confidence, low_confidence=True)
        if decision == "rewrite":
            return LowConfidenceEvent(search_query=ev.search_query, confidence=assessment.confidence)
        if decision == "try_structured":
            return StructuredQueryEvent()
        return await self._finish(ctx, NO_ANSWER, [])

    @step
    async def rewrite_query(self, ctx: Context[RAGState], ev: LowConfidenceEvent) -> SemanticSearchEvent:
        """Search again from a different angle: an English, keyword-rich query."""
        state = await ctx.store.get_state()
        new_query = (
            await self.get_llm().apredict(REWRITE_PROMPT, question=state.question, previous=ev.search_query)
        ).strip().strip('"')
        if not new_query or new_query.lower() == ev.search_query.lower():
            new_query = f"{state.question} documentation decision rule"
        await self._log(ctx, f"ניסוח מחדש של השאילתה: {new_query}")
        return SemanticSearchEvent(search_query=new_query)

    @step
    async def synthesize(self, ctx: Context[RAGState], ev: ContextReady) -> StopEvent:
        """Response Synthesizer: the LLM writes the answer from the retrieved chunks."""
        state = await ctx.store.get_state()
        synthesizer = get_response_synthesizer(llm=self.get_llm(), response_mode="compact", text_qa_template=QA_PROMPT)
        response = await synthesizer.asynthesize(state.question, ev.nodes)
        answer = str(response).strip() or NO_ANSWER
        if ev.low_confidence:
            answer = "⚠️ ביטחון נמוך: נמצאו רק קטעים חלשים בתיעוד, כדאי לבדוק את המקורות.\n\n" + answer
        sources = [
            {
                "tool": n.node.metadata.get("tool"),
                "file": n.node.metadata.get("file"),
                "section": n.node.metadata.get("section", ""),
                "lines": [n.node.metadata.get("line_start"), n.node.metadata.get("line_end")],
                "score": round(n.score or 0.0, 3),
            }
            for n in ev.nodes
        ]
        return await self._finish(ctx, answer, sources, confidence=round(ev.confidence, 3))

    # ---- structured path ----

    @step
    async def generate_structured_query(
        self, ctx: Context[RAGState], ev: StructuredQueryEvent
    ) -> StructuredQueryReady | SemanticSearchEvent | StopEvent:
        """Text-to-query: the LLM fills a StructuredQuery that matches our schema."""
        async with ctx.store.edit_state() as state:
            state.tried_structured = True
            question, tried_semantic = state.question, state.tried_semantic
        if self.get_store() is None:
            return SemanticSearchEvent(search_query=question)
        try:
            generator = self._query_generator
            if generator is None:
                from docs_rag.structured.query_gen import generate_query as generator
            query = await generator(question, self.get_store().known_topics())
            query = StructuredQuery.model_validate(query.model_dump())  # re-validate (dates, enums)
        except Exception as exc:
            await self._log(ctx, f"יצירת שאילתה מובנית נכשלה ({type(exc).__name__})")
            if tried_semantic:
                return await self._finish(ctx, NO_ANSWER, [])
            return SemanticSearchEvent(search_query=question)

        await self._log(ctx, "שאילתה מובנית: " + query.model_dump_json(exclude_defaults=True))
        return StructuredQueryReady(query=query.model_dump(mode="json"))

    @step
    async def run_structured_query(
        self, ctx: Context[RAGState], ev: StructuredQueryReady
    ) -> StructuredResultsEvent | SemanticSearchEvent | StopEvent:
        """Runs the query on knowledge.json. Deterministic - no LLM."""
        query = StructuredQuery.model_validate(ev.query)
        items = self.get_store().run(query) if self.get_store() else []
        await self._log(ctx, f"נמצאו {len(items)} פריטים בנתונים המובנים")
        if items:
            return StructuredResultsEvent(query=ev.query, results=items)

        state = await ctx.store.get_state()
        if not state.tried_semantic:
            await self._log(ctx, "אין תוצאות - מעבר לחיפוש סמנטי")
            return SemanticSearchEvent(search_query=state.question)
        return await self._finish(ctx, NO_ANSWER, [])

    @step
    async def answer_from_structured(self, ctx: Context[RAGState], ev: StructuredResultsEvent) -> StopEvent:
        """The LLM phrases a final answer from the (complete) query results."""
        from docs_rag.config import today

        state = await ctx.store.get_state()
        compact = [
            {k: v for k, v in item.items() if v not in (None, [], "") and k not in ("id", "date_source")}
            for item in ev.results[:80]
        ]
        prompt = STRUCTURED_ANSWER_PROMPT.format(
            today=today().isoformat(),
            question=state.question,
            query=json.dumps({k: v for k, v in ev.query.items() if v not in (None, [], False)}, ensure_ascii=False),
            count=len(ev.results),
            items=json.dumps(compact, ensure_ascii=False, indent=1),
        )
        response = await self.get_llm().achat([ChatMessage(role="user", content=prompt)])
        sources = [
            {
                "tool": item["source"]["tool"],
                "file": item["source"]["file"],
                "section": item["source"]["anchor"],
                "lines": list(item["source"]["line_range"]),
                "item": f"{item['type']}: {item['title']} ({item['observed_at']})",
            }
            for item in ev.results
        ]
        return await self._finish(
            ctx, (response.message.content or "").strip() or NO_ANSWER, sources, structured_query=ev.query, item_count=len(ev.results)
        )


async def ask(question: str, workflow: DocsRAGWorkflow | None = None) -> dict:
    """Convenience helper: run the workflow once and return its result dict."""
    workflow = workflow or DocsRAGWorkflow()
    return await workflow.run(question=question)

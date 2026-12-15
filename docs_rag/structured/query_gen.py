"""Text-to-query: the LLM turns a question into a StructuredQuery."""

from __future__ import annotations

from llama_index.core import PromptTemplate

from docs_rag.config import get_llm, today
from docs_rag.structured.store import StructuredQuery

QUERY_GEN_PROMPT = PromptTemplate(
    "Translate the user's question into a query over a JSON knowledge base extracted from\n"
    "the documentation of AI coding tools. Today's date is {today}.\n\n"
    "Item types:\n"
    "- decisions: technical/product decisions (fields: title, summary, topic, tags, rationale, status)\n"
    "- rules: guidelines and conventions (fields: title, summary, topic, tags, scope, status)\n"
    "- warnings: sensitive areas / do-not-touch / known problems (fields: area, severity low|medium|high)\n"
    "- db_changes: database schema changes (fields: table, change_type, fields)\n"
    "Every item has observed_at (YYYY-MM-DD), status (active|superseded|proposed) and\n"
    "source.tool (kiro | claude_code | cursor).\n\n"
    "Topics that exist in the data: {topics}\n\n"
    "Guidelines:\n"
    "- 'list all X' -> choose item_types, leave keywords empty, no limit.\n"
    "- 'latest / current / valid now' -> latest_per_topic=true (and keywords for the subject).\n"
    "- Time ranges ('last week', 'this month', 'since November') -> compute since/until from today.\n"
    "- keywords must be English, lowercase, short and include synonyms\n"
    "  (e.g. RTL -> ['rtl', 'right-to-left', 'dir']). The data is in English even if the question is not.\n"
    "- Prefer fewer filters: a filter that is too strict returns nothing.\n\n"
    "Question: {question}\n"
)


async def generate_query(question: str, topics: list[str]) -> StructuredQuery:
    return await get_llm().astructured_predict(
        StructuredQuery,
        QUERY_GEN_PROMPT,
        question=question,
        today=today().isoformat(),
        topics=", ".join(topics) or "(none)",
    )

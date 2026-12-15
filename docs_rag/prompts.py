"""Prompt templates used across the app."""

from llama_index.core import PromptTemplate

QA_PROMPT = PromptTemplate(
    "You answer questions about a software project, based ONLY on the documentation\n"
    "that AI coding tools (Kiro, Claude Code, Cursor...) keep about it.\n"
    "Each context chunk starts with its tool, file and section.\n\n"
    "Context:\n---------------------\n{context_str}\n---------------------\n\n"
    "Rules:\n"
    "- Answer in the same language as the question.\n"
    "- If chunks disagree, prefer the most recent one (look at dates) and mention the change.\n"
    "- Mention the source tool and file for each fact, e.g. (cursor: .cursor/rules/frontend.mdc).\n"
    "- If the context does not contain the answer, say so clearly. Do not invent facts.\n\n"
    "Question: {query_str}\nAnswer: "
)

REWRITE_PROMPT = PromptTemplate(
    "A semantic search over English technical documentation (rules, specs, decision logs,\n"
    "changelogs written by AI coding tools) did not find good results for this question.\n"
    "Rewrite it as ONE English search query: translate it if needed, expand abbreviations,\n"
    "and add likely technical keywords and synonyms. Return only the query.\n\n"
    "Original question: {question}\n"
    "Previous search query: {previous}\n"
    "New search query: "
)

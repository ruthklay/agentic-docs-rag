"""Gradio chat UI.  Run:  python app.py  and open http://127.0.0.1:7860"""

from __future__ import annotations

import asyncio

import gradio as gr

from docs_rag.extraction.extract import sync_knowledge
from docs_rag.indexing import sync_index
from docs_rag.workflow import DocsRAGWorkflow
from docs_rag.workflow.events import ProgressEvent

workflow = DocsRAGWorkflow()

EXAMPLES = [
    "How do I install the project locally?",
    "מה הצבע העיקרי שנבחר לדיזיין של המערכת?",
    "לאילו שפות הוחלט לתרגם את הכיתובים בממשק?",
    "אילו שדות נוספו או הוסרו מטבלאות קיימות?",
    "מה ההנחיה העדכנית לגבי שימוש ב-RTL בממשק?",
    "תן לי רשימה של כל ההחלטות הטכניות שהתקבלו בפרויקט",
    "אילו דברים סומנו כרגישים או 'לא לגעת' בשבוע האחרון?",
    "האם קיימת מגבלה טכנית שחוזרת בכמה מסמכים שונים?",
]

ROUTE_LABEL = {"semantic": "🔎 חיפוש סמנטי", "structured": "🗂️ שליפה מנתונים מובנים"}


def format_details(result: dict) -> str:
    lines = ["", "---", f"**ניתוב:** {ROUTE_LABEL.get(result['route'], result['route'] or '-')}"]
    if result.get("route_reason"):
        lines.append(f"<small>{result['route_reason']}</small>")
    if result.get("structured_query"):
        q = {k: v for k, v in result["structured_query"].items() if v not in (None, [], False)}
        lines.append(f"**שאילתה:** `{q}`")
    if result["sources"]:
        lines.append("**מקורות:**")
        seen = set()
        for s in result["sources"]:
            key = (s["file"], tuple(s["lines"]))
            if key in seen:
                continue
            seen.add(key)
            extra = f" · score {s['score']}" if "score" in s else ""
            lines.append(f"- `{s['tool']}` · `{s['file']}` (שורות {s['lines'][0]}-{s['lines'][1]}){extra}")
    return "\n".join(lines)


async def respond(message: str, history: list):
    progress: list[str] = []
    try:
        handler = workflow.run(question=message)
        async for ev in handler.stream_events():
            if isinstance(ev, ProgressEvent):
                progress.append(f"⏳ {ev.message}")
                yield "\n\n".join(progress)
        result = await handler
    except Exception as exc:
        yield f"❌ שגיאה: {type(exc).__name__}: {exc}"
        return
    yield result["answer"] + "\n" + format_details(result)


async def resync() -> str:
    """Re-index only the md files that changed since the last sync."""
    plan = await asyncio.to_thread(sync_index)
    kb = await asyncio.to_thread(sync_knowledge)
    workflow._store_loaded = False  # reload knowledge.json on next question
    counts = ", ".join(f"{k}: {len(v)}" for k, v in kb["items"].items())
    return f"✅ אינדקס: {plan.summary()}\n\nפריטים מובנים: {counts}"


with gr.Blocks(title="Agentic Docs RAG", css="footer{display:none}") as demo:
    gr.Markdown(
        "# 🤖 Agentic Docs RAG\n"
        "שאלי שאלות על ההחלטות, הכללים והאזהרות שכלי ה-AI (Kiro, Claude Code, Cursor) תיעדו בפרויקט.",
        rtl=True,
    )
    gr.ChatInterface(
        respond,
        type="messages",
        chatbot=gr.Chatbot(type="messages", rtl=True, height=520),
        examples=EXAMPLES,
        cache_examples=False,
    )
    with gr.Accordion("🔄 סנכרון קבצי md", open=False):
        sync_btn = gr.Button("סנכרון (רק קבצים שהשתנו)")
        sync_out = gr.Markdown(rtl=True)
        sync_btn.click(resync, outputs=sync_out)


if __name__ == "__main__":
    demo.launch()

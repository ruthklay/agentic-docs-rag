"""Sanity checks and routing validations. Pure functions - no LLM, no network."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal, Sequence

MIN_QUESTION_CHARS = 3
MAX_QUESTION_CHARS = 1000


def validate_question(question: object) -> tuple[bool, str]:
    """Reject input that cannot be a real question. Returns (ok, error message in Hebrew)."""
    if not isinstance(question, str):
        return False, "לא התקבלה שאלה."
    text = question.strip()
    if not text:
        return False, "השאלה ריקה - כתבי שאלה על הפרויקט."
    if len(text) < MIN_QUESTION_CHARS:
        return False, "השאלה קצרה מדי. נסי לנסח שאלה מלאה."
    if len(text) > MAX_QUESTION_CHARS:
        return False, f"השאלה ארוכה מדי (מעל {MAX_QUESTION_CHARS} תווים). נסי לקצר."
    if not re.search(r"[A-Za-z\u0590-\u05FF\u0600-\u06FF0-9]", text):
        return False, "השאלה לא מכילה מילים. נסי לנסח אותה מחדש."
    return True, ""


RetrievalStatus = Literal["ok", "low_confidence", "empty"]


@dataclass(frozen=True)
class RetrievalAssessment:
    status: RetrievalStatus
    confidence: float  # best score among the nodes (0 when empty)


def assess_retrieval(scores: Sequence[float | None], min_score: float) -> RetrievalAssessment:
    """Decide whether the retrieved context is good enough to answer from."""
    valid = [s for s in scores if s is not None]
    if not scores:
        return RetrievalAssessment("empty", 0.0)
    confidence = max(valid) if valid else 0.0
    if confidence < min_score:
        return RetrievalAssessment("low_confidence", confidence)
    return RetrievalAssessment("ok", confidence)


def next_step_after_retrieval(
    assessment: RetrievalAssessment,
    attempts: int,
    max_attempts: int,
    structured_available: bool,
    tried_structured: bool,
) -> Literal["answer", "answer_low_confidence", "rewrite", "try_structured", "give_up"]:
    """The routing decision after a semantic search, as a pure function (easy to test)."""
    if assessment.status == "ok":
        return "answer"
    if attempts < max_attempts:
        return "rewrite"  # search again from a different angle
    if assessment.status == "low_confidence":
        return "answer_low_confidence"  # weak context is better than none - but say so
    if structured_available and not tried_structured:
        return "try_structured"
    return "give_up"

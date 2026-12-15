import pytest

from docs_rag.workflow.validation import (
    RetrievalAssessment,
    assess_retrieval,
    next_step_after_retrieval,
    validate_question,
)


@pytest.mark.parametrize("q", ["", "   ", None, 42, "?", "!!!???", "x" * 1001])
def test_invalid_questions(q):
    ok, msg = validate_question(q)
    assert not ok and msg


@pytest.mark.parametrize("q", ["How do I install?", "מה הצבע העיקרי?", "DB changes?"])
def test_valid_questions(q):
    assert validate_question(q) == (True, "")


def test_assess_retrieval():
    assert assess_retrieval([], 0.3).status == "empty"
    assert assess_retrieval([0.1, 0.2], 0.3) == RetrievalAssessment("low_confidence", 0.2)
    assert assess_retrieval([0.1, 0.8], 0.3) == RetrievalAssessment("ok", 0.8)
    assert assess_retrieval([None], 0.3).status == "low_confidence"


def test_next_step_after_retrieval():
    ok = RetrievalAssessment("ok", 0.9)
    low = RetrievalAssessment("low_confidence", 0.1)
    empty = RetrievalAssessment("empty", 0.0)
    kw = dict(max_attempts=2, structured_available=True, tried_structured=False)
    assert next_step_after_retrieval(ok, attempts=1, **kw) == "answer"
    assert next_step_after_retrieval(low, attempts=1, **kw) == "rewrite"
    assert next_step_after_retrieval(low, attempts=2, **kw) == "answer_low_confidence"
    assert next_step_after_retrieval(empty, attempts=2, **kw) == "try_structured"
    assert next_step_after_retrieval(empty, attempts=2, max_attempts=2, structured_available=True,
                                     tried_structured=True) == "give_up"

from datetime import date

import pytest
from pydantic import ValidationError

from docs_rag.structured.store import KnowledgeStore, StructuredQuery
from tests.fixtures import KNOWLEDGE


@pytest.fixture
def store():
    return KnowledgeStore(KNOWLEDGE)


def ids(items):
    return [i["id"] for i in items]


def test_list_all_of_a_type(store):
    assert set(ids(store.run(StructuredQuery(item_types=["decisions"])))) == {"dec-1", "dec-2", "dec-3"}


def test_time_range(store):
    q = StructuredQuery(item_types=["warnings"], since=date(2026, 12, 8))
    assert ids(q and store.run(q)) == ["war-2", "war-1"]  # newest first


def test_latest_per_topic(store):
    q = StructuredQuery(keywords=["rtl"], latest_per_topic=True)
    assert ids(store.run(q)) == ["rul-2"]


def test_keywords_are_case_insensitive_and_any(store):
    q = StructuredQuery(keywords=["TEAL", "nothing-matches-this"])
    assert ids(store.run(q)) == ["dec-2"]


def test_filters_combine(store):
    q = StructuredQuery(item_types=["warnings"], severities=["high"], tools=["cursor"])
    assert ids(store.run(q)) == ["war-1"]
    q = StructuredQuery(item_types=["db_changes"], tables=["users"])
    assert ids(store.run(q)) == ["dbc-2"]


def test_limit_and_sort(store):
    q = StructuredQuery(sort="oldest", limit=2)
    assert ids(store.run(q)) == ["dec-1", "rul-1"]


def test_invalid_query_is_rejected():
    with pytest.raises(ValidationError):
        StructuredQuery(since=date(2026, 12, 10), until=date(2026, 12, 1))
    with pytest.raises(ValidationError):
        StructuredQuery(item_types=["recipes"])

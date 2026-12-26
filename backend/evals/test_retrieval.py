"""Tests for RAG retrieval metrics and owner isolation."""

from __future__ import annotations

import pytest

from evals.runners import (
    RetrievedItem,
    evaluate_rag,
    evaluate_rag_isolation,
)


def _rag_example(example_id: str, query: str, source_text: str, snippet: str, concepts: list[str]) -> dict:
    return {
        "id": example_id,
        "type": "rag",
        "category": "rag",
        "difficulty": "beginner",
        "query": query,
        "source_title": f"doc-{example_id}",
        "source_text": source_text,
        "relevant_snippet": snippet,
        "expected_concepts": concepts,
        "evaluation_criteria": ["correctness", "relevance"],
        "source_context": source_text,
    }


class _FixedRetriever:
    def __init__(self, ranking: dict[str, list[RetrievedItem]]) -> None:
        self._ranking = ranking

    def __call__(self, query: str, k: int):
        return self._ranking.get(query, [])[:k]


def _doc(doc_id: str, content: str, *, owner_id=None, is_global=False) -> RetrievedItem:
    return RetrievedItem(id=doc_id, content=content, owner_id=owner_id, is_global=is_global)


def test_rag_perfect_retrieval():
    examples = [
        _rag_example("r1", "what are vectors", "Vector databases store embedding vectors for semantic search.", "Vector databases store embedding vectors", ["vector", "embedding"]),
        _rag_example("r2", "what is bson", "BSON is a binary representation of JSON used by MongoDB.", "BSON is a binary representation of JSON", ["bson", "json"]),
    ]
    retriever = _FixedRetriever(
        {
            "what are vectors": [_doc("r1", "Vector databases store embedding vectors for semantic search.")],
            "what is bson": [_doc("r2", "BSON is a binary representation of JSON used by MongoDB.")],
        }
    )
    result = evaluate_rag(examples, retriever, top_k=6)
    assert result.aggregate["precision_at_k"] == 1.0
    assert result.aggregate["recall_at_k"] == 1.0
    assert result.aggregate["mrr"] == 1.0
    assert result.aggregate["passed"] == 2
    assert result.aggregate["owner_isolation_ok"] is True


def test_rag_partial_retrieval():
    examples = [
        _rag_example("r1", "what are vectors", "Vector databases store embedding vectors.", "Vector databases store embedding vectors", ["vector"]),
    ]
    distractor = _doc("d1", "Completely unrelated agriculture content about crops.")
    retriever = _FixedRetriever(
        {"what are vectors": [distractor, _doc("r1", "Vector databases store embedding vectors.")]}
    )
    result = evaluate_rag(examples, retriever, top_k=2)
    assert result.per_example[0]["precision_at_k"] == 0.5
    assert result.per_example[0]["recall_at_k"] == 1.0
    assert result.per_example[0]["mrr"] == 0.5


def test_rag_irrelevant_retrieval_fails():
    examples = [
        _rag_example("r1", "what are vectors", "Vector databases store embeddings.", "Vector databases store embeddings", ["vector"]),
    ]
    distractor = _doc("d1", "Nothing to do with vectors: history of the Byzantine empire.")
    retriever = _FixedRetriever({"what are vectors": [distractor]})
    result = evaluate_rag(examples, retriever, top_k=6)
    assert result.per_example[0]["precision_at_k"] == 0.0
    assert result.per_example[0]["recall_at_k"] == 0.0
    assert result.per_example[0]["passed"] is False
    assert result.aggregate["failed_examples"] == ["r1"]


def test_rag_owner_isolation_flags_leak():
    examples = [
        _rag_example("r1", "what are vectors", "Vector databases store embeddings.", "Vector databases store embeddings", ["vector"]),
    ]
    # The requester owns r1 but a leaked chunk from another user is also returned.
    leaked = _doc("other-doc", "Sensitive other-user content about vectors.", owner_id="user-b", is_global=False)
    own = _doc("r1", "Vector databases store embeddings.", owner_id="user-a", is_global=False)
    retriever = _FixedRetriever({"what are vectors": [leaked, own]})
    result = evaluate_rag(examples, retriever, top_k=6, requester_id="user-a")
    assert result.per_example[0]["isolation_ok"] is False
    assert result.per_example[0]["leaked_ids"] == ["other-doc"]
    assert result.per_example[0]["passed"] is False
    assert result.aggregate["owner_isolation_ok"] is False


def test_rag_isolation_helper():
    own = _doc("a", "content", owner_id="user-a", is_global=False)
    other = _doc("b", "content", owner_id="user-b", is_global=False)
    global_ = _doc("c", "content", is_global=True)
    assert evaluate_rag_isolation([own, global_], requester_id="user-a") is True
    assert evaluate_rag_isolation([own, other], requester_id="user-a") is False
    assert evaluate_rag_isolation([global_], requester_id="user-a") is True
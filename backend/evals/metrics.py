"""Deterministic evaluation metrics.

All functions are pure and side-effect free so evaluation runs are reproducible.
No function invents data: metrics are computed from the inputs supplied.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from typing import Iterable, Sequence

_TOKEN_RE = re.compile(r"\w+", flags=re.UNICODE)


def _tokens(text: str | None) -> list[str]:
    if not text:
        return []
    normalized = unicodedata.normalize("NFKD", str(text))
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return [token.lower() for token in _TOKEN_RE.findall(normalized)]


def _token_set(text: str | None) -> set[str]:
    return set(_tokens(text))


def jaccard_similarity(a: str | None, b: str | None) -> float:
    """Jaccard similarity over token sets (0.0-1.0)."""
    set_a = _token_set(a)
    set_b = _token_set(b)
    if not set_a and not set_b:
        return 1.0
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


def near_duplicate_pairs(
    texts: Sequence[str],
    *,
    threshold: float = 0.85,
) -> list[tuple[int, int, float]]:
    """Return ``(i, j, similarity)`` pairs whose Jaccard similarity exceeds threshold."""
    pairs: list[tuple[int, int, float]] = []
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            similarity = jaccard_similarity(texts[i], texts[j])
            if similarity >= threshold:
                pairs.append((i, j, similarity))
    return pairs


def duplicate_rate(texts: Sequence[str], *, threshold: float = 0.85) -> float:
    """Fraction of items involved in at least one near-duplicate pair (0.0-1.0)."""
    if not texts:
        return 0.0
    flagged = [False] * len(texts)
    for i, j, _ in near_duplicate_pairs(texts, threshold=threshold):
        flagged[i] = True
        flagged[j] = True
    return sum(flagged) / len(texts)


def precision_at_k(retrieved: Iterable[str], relevant: Iterable[str], k: int | None = None) -> float:
    """Fraction of the top-k retrieved items that are relevant (0.0-1.0)."""
    relevant_set = set(relevant)
    retrieved_list = list(retrieved)
    if k is not None:
        retrieved_list = retrieved_list[:k]
    if not retrieved_list:
        return 0.0
    return sum(1 for item in retrieved_list if item in relevant_set) / len(retrieved_list)


def recall_at_k(retrieved: Iterable[str], relevant: Iterable[str], k: int | None = None) -> float:
    """Fraction of all relevant items found in the top-k retrieved (0.0-1.0)."""
    relevant_set = set(relevant)
    if not relevant_set:
        return 0.0
    retrieved_list = list(retrieved)
    if k is not None:
        retrieved_list = retrieved_list[:k]
    return sum(1 for item in relevant_set if item in retrieved_list) / len(relevant_set)


def mean_reciprocal_rank(
    ranked_lists: Sequence[Sequence[str]],
    relevant_fn,
) -> float:
    """Mean reciprocal rank. ``relevant_fn(item) -> bool`` marks a relevant item."""
    if not ranked_lists:
        return 0.0
    reciprocals: list[float] = []
    for ranked in ranked_lists:
        rank = 0
        reciprocal = 0.0
        for item in ranked:
            rank += 1
            if relevant_fn(item):
                reciprocal = 1.0 / rank
                break
        reciprocals.append(reciprocal)
    return sum(reciprocals) / len(reciprocals)


def concept_coverage(
    predicted_concepts: Iterable[str],
    expected_concepts: Iterable[str],
) -> float:
    """Fraction of expected concepts present in the predicted concepts (0.0-1.0).

    Lexical proxy for conceptual overlap. It is NOT a substitute for semantic
    judging and must not be used to score free-form answers.
    """
    expected = {_norm(c) for c in expected_concepts if _norm(c)}
    predicted = {_norm(c) for c in predicted_concepts if _norm(c)}
    if not expected:
        return 0.0
    return len(expected & predicted) / len(expected)


def lexical_overlap(predicted: str | None, reference: str | None) -> float:
    """Token-level lexical overlap between two free-text strings (0.0-1.0).

    A cheap relevance/provenance proxy. It is biased by shared boilerplate and
    must not be used as the sole answer-quality signal.
    """
    pred_tokens = _tokens(predicted)
    ref_tokens = _tokens(reference)
    if not pred_tokens or not ref_tokens:
        return 0.0
    pred_counts = Counter(pred_tokens)
    ref_counts = Counter(ref_tokens)
    overlap = sum(min(pred_counts[token], ref_counts[token]) for token in set(pred_tokens))
    return overlap / len(pred_tokens)


def _norm(text: str) -> str:
    return " ".join(_tokens(text))


def mean(values: Iterable[float]) -> float:
    values_list = list(values)
    return sum(values_list) / len(values_list) if values_list else 0.0


def safe_divide(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0
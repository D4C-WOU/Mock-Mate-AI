"""Evaluation runners for question generation, answer evaluation, and RAG retrieval.

Runners are deterministic given their inputs. Semantic/LLM-judge components are
pluggable via callables so the framework runs without a live model by default
and can be pointed at a real provider when available.

IMPORTANT: scores produced by the built-in deterministic self-test generators
describe the harness/dataset, not a real model. Reports set
``is_real_model_run`` accordingly; never treat a simulated run as a benchmark.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Sequence

from app.ai.evaluation.rubric import (
    AnswerEvaluationOutput,
    GeneratedQuestionOutput,
    compute_weighted_overall_score,
)
from evals.metrics import (
    concept_coverage,
    duplicate_rate,
    jaccard_similarity,
    lexical_overlap,
    mean,
    near_duplicate_pairs,
    precision_at_k,
    recall_at_k,
    mean_reciprocal_rank,
)


def band_from_score(score: float) -> str:
    if score >= 80.0:
        return "high"
    if score >= 60.0:
        return "medium"
    return "low"


@dataclass
class QuestionGenerationResult:
    per_example: list[dict[str, Any]]
    aggregate: dict[str, Any]


def evaluate_question_generation(
    examples: Sequence[dict[str, Any]],
    generate_fn: Callable[[dict[str, Any]], GeneratedQuestionOutput],
    *,
    duplicate_threshold: float = 0.85,
) -> QuestionGenerationResult:
    """Evaluate generated questions against objective/structural properties.

    Checks: schema validity (enforced by the output model), difficulty alignment,
    topic/concept relevance, length/clarity, duplicate/near-duplicate rate, and
    (when source context exists) whether the generation references it.

    Semantic correctness and "unsupported assumptions" require a judge; this
    runner does not invent them. Pass a judge-enabled generator for those.
    """
    per_example: list[dict[str, Any]] = []
    generated_texts: list[str] = []

    for example in examples:
        generated = generate_fn(example)
        generated_texts.append(generated.question_text)

        difficulty_match = generated.difficulty == example["difficulty"]
        topic_relevance = jaccard_similarity(generated.topic, example["topic"])
        concept_coverage_score = concept_coverage(
            generated.expected_concepts, example["expected_concepts"]
        )
        length_ok = 10 <= len(generated.question_text) <= 2000
        criteria_ok = 1 <= len(generated.evaluation_criteria) <= 8

        context_used: bool | None = None
        source_context = example.get("source_context")
        if source_context:
            context_used = lexical_overlap(generated.question_text, source_context) > 0.0

        failures: list[str] = []
        if not difficulty_match:
            failures.append("difficulty_mismatch")
        if topic_relevance < 0.5:
            failures.append("low_topic_relevance")
        if concept_coverage_score < 0.5:
            failures.append("low_concept_coverage")
        if not length_ok:
            failures.append("length_out_of_range")
        if not criteria_ok:
            failures.append("invalid_criteria_count")

        per_example.append(
            {
                "id": example["id"],
                "category": example["category"],
                "difficulty": example["difficulty"],
                "difficulty_match": difficulty_match,
                "topic_relevance": round(topic_relevance, 4),
                "concept_coverage": round(concept_coverage_score, 4),
                "length_ok": length_ok,
                "criteria_ok": criteria_ok,
                "context_used": context_used,
                "passed": not failures,
                "failures": failures,
            }
        )

    dup_rate = duplicate_rate(generated_texts, threshold=duplicate_threshold)
    duplicate_pairs = len(near_duplicate_pairs(generated_texts, threshold=duplicate_threshold))

    aggregate = {
        "total": len(per_example),
        "passed": sum(1 for item in per_example if item["passed"]),
        "failure_rate": round(
            1 - sum(1 for item in per_example if item["passed"]) / len(per_example), 4
        )
        if per_example
        else 0.0,
        "difficulty_alignment": round(
            mean([1.0 if i["difficulty_match"] else 0.0 for i in per_example]), 4
        ),
        "topic_relevance": round(mean([i["topic_relevance"] for i in per_example]), 4),
        "concept_coverage": round(mean([i["concept_coverage"] for i in per_example]), 4),
        "duplicate_rate": round(dup_rate, 4),
        "duplicate_pair_count": duplicate_pairs,
        "length_ok_rate": round(mean([1.0 if i["length_ok"] else 0.0 for i in per_example]), 4),
        "by_category": _group_pass_rate(per_example, "category"),
        "by_difficulty": _group_pass_rate(per_example, "difficulty"),
        "failed_examples": [item["id"] for item in per_example if not item["passed"]],
    }
    return QuestionGenerationResult(per_example=per_example, aggregate=aggregate)


@dataclass
class AnswerEvaluationResult:
    per_example: list[dict[str, Any]]
    aggregate: dict[str, Any]


def evaluate_answer_eval(
    examples: Sequence[dict[str, Any]],
    judge_fn: Callable[[dict[str, Any]], AnswerEvaluationOutput],
) -> AnswerEvaluationResult:
    """Evaluate answer-assessment quality using deterministic consistency checks.

    ``judge_fn`` returns an ``AnswerEvaluationOutput`` (the five criterion
    scores). The runner recomputes the overall score from the rubric (so a
    self-consistent, non-keyword-biased score is enforced) and checks:

    - rubric consistency (recomputed overall vs judge-reported overall),
    - expected-band agreement vs the example's reference quality/band,
    - fairness to concise correct answers,
    - no reward for irrelevant verbosity (long but incorrect answers must score low).

    A judge that rewards keyword stuffing or verbosity is flagged, not trusted.
    """
    per_example: list[dict[str, Any]] = []

    for example in examples:
        data = judge_fn(example)
        recomputed = float(
            compute_weighted_overall_score(
                correctness=data.correctness_score,
                conceptual_understanding=data.conceptual_understanding_score,
                completeness=data.completeness_score,
                depth=data.depth_score,
                communication=data.communication_score,
            )
        )
        rubric_consistent = abs(recomputed - data.overall_score) <= 0.011
        expected_band = example["expected_overall_band"]
        actual_band = band_from_score(recomputed)
        band_matches = actual_band == expected_band

        reference_quality = example["reference_quality"]
        if reference_quality == "correct":
            quality_ok = actual_band in {"high", "medium"} and data.meets_expected_standard
        elif reference_quality == "incorrect":
            quality_ok = actual_band == "low"
        else:  # partial
            quality_ok = actual_band in {"medium", "high"}

        answer_text = example.get("candidate_answer", "")
        answer_length = len(answer_text.split())
        # Verbosity penalty check: a very long answer that is still incorrect
        # must not receive a high score.
        verbosity_penalty = not (answer_length > 120 and actual_band == "high")

        per_example.append(
            {
                "id": example["id"],
                "category": example["category"],
                "difficulty": example["difficulty"],
                "reference_quality": reference_quality,
                "expected_overall_band": expected_band,
                "recomputed_overall": round(recomputed, 2),
                "judge_reported_overall": data.overall_score,
                "rubric_consistent": rubric_consistent,
                "band_matches": band_matches,
                "quality_ok": quality_ok,
                "verbosity_not_rewarded": verbosity_penalty,
                "answer_length_words": answer_length,
                "passed": rubric_consistent and band_matches and quality_ok and verbosity_penalty,
            }
        )

    failed = [item["id"] for item in per_example if not item["passed"]]
    aggregate = {
        "total": len(per_example),
        "passed": len(per_example) - len(failed),
        "failure_rate": round(len(failed) / len(per_example), 4) if per_example else 0.0,
        "rubric_consistency": round(
            mean([1.0 if i["rubric_consistent"] else 0.0 for i in per_example]), 4
        ),
        "band_agreement": round(mean([1.0 if i["band_matches"] else 0.0 for i in per_example]), 4),
        "quality_agreement": round(mean([1.0 if i["quality_ok"] else 0.0 for i in per_example]), 4),
        "verbosity_non_rewarded": all(i["verbosity_not_rewarded"] for i in per_example),
        "by_category": _group_pass_rate(per_example, "category"),
        "by_difficulty": _group_pass_rate(per_example, "difficulty"),
        "failed_examples": failed,
    }
    return AnswerEvaluationResult(per_example=per_example, aggregate=aggregate)


@dataclass
class RetrievedItem:
    id: str
    content: str
    owner_id: str | None = None
    is_global: bool = False


@dataclass
class RagEvaluationResult:
    per_example: list[dict[str, Any]]
    aggregate: dict[str, Any]


def evaluate_rag(
    examples: Sequence[dict[str, Any]],
    retrieve_fn: Callable[[str, int], Sequence[RetrievedItem]],
    *,
    top_k: int = 6,
    requester_id: str | None = None,
) -> RagEvaluationResult:
    """Evaluate retrieval quality with precision/recall/MRR and context relevance.

    ``retrieve_fn(query, k)`` returns retrieved items with ids and content. The
    gold document for each example is its own ``id`` (the source that contains
    ``relevant_snippet``). Owner isolation is enforced when ``requester_id`` is
    supplied: non-global chunks owned by another user are failures.
    """
    per_example: list[dict[str, Any]] = []

    for example in examples:
        retrieved = list(retrieve_fn(example["query"], top_k))
        gold_id = example["id"]
        relevant_set = {gold_id}

        leaked = [
            item
            for item in retrieved
            if requester_id is not None
            and not item.is_global
            and item.owner_id is not None
            and item.owner_id != requester_id
        ]
        isolation_ok = not leaked

        prec = precision_at_k([item.id for item in retrieved], relevant_set, k=top_k)
        rec = recall_at_k([item.id for item in retrieved], relevant_set, k=top_k)
        mrr = mean_reciprocal_rank([[item.id for item in retrieved]], lambda i: i == gold_id)

        if retrieved:
            context_reference = " ".join(example["expected_concepts"])
            context_relevance = mean(
                lexical_overlap(item.content, context_reference) for item in retrieved
            )
        else:
            context_relevance = 0.0

        passed = isolation_ok and prec > 0.0 and rec > 0.0

        per_example.append(
            {
                "id": example["id"],
                "category": example["category"],
                "difficulty": example["difficulty"],
                "precision_at_k": round(prec, 4),
                "recall_at_k": round(rec, 4),
                "mrr": round(mrr, 4),
                "context_relevance": round(context_relevance, 4),
                "isolation_ok": isolation_ok,
                "leaked_ids": [item.id for item in leaked],
                "passed": passed,
            }
        )

    aggregate = {
        "total": len(per_example),
        "passed": sum(1 for item in per_example if item["passed"]),
        "failure_rate": round(
            1 - sum(1 for item in per_example if item["passed"]) / len(per_example), 4
        )
        if per_example
        else 0.0,
        "precision_at_k": round(mean([i["precision_at_k"] for i in per_example]), 4),
        "recall_at_k": round(mean([i["recall_at_k"] for i in per_example]), 4),
        "mrr": round(mean([i["mrr"] for i in per_example]), 4),
        "context_relevance": round(mean([i["context_relevance"] for i in per_example]), 4),
        "owner_isolation_ok": all(i["isolation_ok"] for i in per_example),
        "by_category": _group_pass_rate(per_example, "category"),
        "by_difficulty": _group_pass_rate(per_example, "difficulty"),
        "failed_examples": [item["id"] for item in per_example if not item["passed"]],
    }
    return RagEvaluationResult(per_example=per_example, aggregate=aggregate)


def evaluate_rag_isolation(
    retrieved: Sequence[RetrievedItem],
    *,
    requester_id: str | None,
) -> bool:
    """Return True when no non-global chunk belongs to another user."""
    for item in retrieved:
        if item.is_global or item.owner_id is None:
            continue
        if requester_id is not None and item.owner_id != requester_id:
            return False
    return True


def _group_pass_rate(items: Sequence[dict[str, Any]], key: str) -> dict[str, float]:
    grouped: dict[str, list[float]] = {}
    for item in items:
        grouped.setdefault(str(item.get(key)), []).append(1.0 if item.get("passed") else 0.0)
    return {name: round(sum(vals) / len(vals), 4) for name, vals in grouped.items()}
"""Run the MockMate evaluation framework and emit a machine-readable report.

Default mode is deterministic and requires no API key or database: it exercises
the harness and dataset with self-test doubles and computes retrieval metrics
with a real lexical retriever over the dataset sources. This is a harness/dataset
self-check, NOT a production model benchmark (``is_real_model_run`` is false).

Use ``--live`` to evaluate real LLM outputs for question generation and answer
evaluation (requires configured provider credentials). RAG retrieval is a
deterministic retrieval evaluation in all modes; a live retriever against an
indexed corpus can be wired separately.

Examples:
    python -m evals.run_evaluation
    python -m evals.run_evaluation --output reports/latest.json
    python -m evals.run_evaluation --compare reports/previous.json
    python -m evals.run_evaluation --types question_generation,answer_eval
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Sequence

from evals.dataset import default_dataset_path, examples_by_type, load_dataset, validate_dataset
from evals.report import build_report, compare_runs
from evals.runners import (
    evaluate_answer_eval,
    evaluate_question_generation,
    evaluate_rag,
)
from evals.simulators import (
    SimulationAnswerJudge,
    SimulationQuestionGenerator,
    SimulationRetriever,
)


def _build_results(
    dataset: dict,
    *,
    live: bool,
    top_k: int,
) -> tuple[dict[str, dict], dict[str, bool]]:
    by_type = examples_by_type(dataset)
    results: dict[str, dict] = {}
    live_flags: dict[str, bool] = {}

    qg_examples = by_type.get("question_generation", [])
    if qg_examples:
        if live:
            from app.ai.llm.factory import create_llm_provider

            provider = create_llm_provider()
            generator = _LiveQuestionGenerator(provider)
        else:
            generator = SimulationQuestionGenerator()
        result = evaluate_question_generation(qg_examples, generator)
        results["question_generation"] = result.aggregate
        live_flags["question_generation"] = live

    ae_examples = by_type.get("answer_eval", [])
    if ae_examples:
        if live:
            from app.ai.llm.factory import create_llm_provider

            provider = create_llm_provider()
            judge = _LiveAnswerJudge(provider)
        else:
            judge = SimulationAnswerJudge()
        result = evaluate_answer_eval(ae_examples, judge)
        results["answer_eval"] = result.aggregate
        live_flags["answer_eval"] = live

    rag_examples = by_type.get("rag", [])
    if rag_examples:
        retriever = SimulationRetriever(rag_examples)
        result = evaluate_rag(rag_examples, retriever.retrieve, top_k=top_k)
        results["rag"] = result.aggregate
        live_flags["rag"] = False  # deterministic retrieval evaluation

    return results, live_flags


class _LiveQuestionGenerator:
    def __init__(self, provider: Any) -> None:
        self._provider = provider

    def __call__(self, example: dict) -> Any:
        from app.ai.evaluation.rubric import GeneratedQuestionOutput
        from app.ai.prompts.interviewer import build_question_prompt

        prompt = build_question_prompt(
            category=example["category"],
            difficulty=example["difficulty"],
            topic=example["topic"],
            target_skills=example["expected_concepts"],
            missing_skills=[],
            resume_context=None,
            job_description_context=None,
            retrieved_context=example.get("source_context"),
        )
        result = self._provider.generate_structured(
            GeneratedQuestionOutput,
            system_prompt="You are a precise technical interview question generator.",
            user_prompt=prompt,
            operation="generate_question",
            temperature=0.2,
        )
        return result.data


class _LiveAnswerJudge:
    def __init__(self, provider: Any) -> None:
        self._provider = provider

    def __call__(self, example: dict) -> Any:
        from app.ai.evaluation.scorer import evaluate_answer_with_llm

        result = evaluate_answer_with_llm(
            self._provider,
            question_text=example["question"],
            topic=example["topic"],
            difficulty=example["difficulty"],
            evaluation_criteria=example["evaluation_criteria"],
            expected_concepts=example["expected_concepts"],
            answer_text=example["candidate_answer"],
        )
        return result.data


def _parse_types(raw: str | None) -> set[str] | None:
    if not raw:
        return None
    return {part.strip() for part in raw.split(",") if part.strip()}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the MockMate evaluation framework.")
    parser.add_argument("--dataset", default=str(default_dataset_path()))
    parser.add_argument("--output", help="Path to write the JSON report.")
    parser.add_argument("--compare", help="Path to a previous report to compare against.")
    parser.add_argument("--types", help="Comma-separated: question_generation,answer_eval,rag")
    parser.add_argument("--top-k", type=int, default=6)
    parser.add_argument("--live", action="store_true", help="Use a real LLM for qg/answer.")
    parser.add_argument("--fail-on-regression", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    dataset = load_dataset(args.dataset)
    errors = validate_dataset(dataset)
    if errors:
        print("Dataset validation failed:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 2

    requested_types = _parse_types(args.types)
    if requested_types is not None:
        dataset = {
            **dataset,
            "examples": [
                e for e in dataset["examples"] if e["type"] in requested_types
            ],
        }
        # Recompute counts for the filtered subset.
        from collections import Counter

        dataset["counts"] = {
            "total": len(dataset["examples"]),
            "by_type": dict(Counter(e["type"] for e in dataset["examples"])),
        }

    started = time.perf_counter()
    results, live_flags = _build_results(dataset, live=args.live, top_k=args.top_k)
    execution_seconds = time.perf_counter() - started

    report = build_report(
        dataset_version=dataset.get("dataset_version", "unknown"),
        dataset_size=len(dataset["examples"]),
        results=results,
        execution_seconds=execution_seconds,
        mode="live" if args.live else "deterministic_self_test",
        is_real_model_run=args.live,
        dataset_valid=True,
    )
    report["live_flags"] = live_flags
    if args.live:
        report["notes"].append(
            "RAG uses a deterministic lexical retriever over dataset sources even in --live mode."
        )

    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if not args.quiet:
        print(json.dumps(_summary(report), indent=2, ensure_ascii=False))
        if args.output:
            print(f"\nReport written to {args.output}")

    if args.compare:
        base = json.loads(Path(args.compare).read_text(encoding="utf-8"))
        comparison = compare_runs(base, report)
        print("\nComparison vs previous run:")
        print(json.dumps(comparison, indent=2, ensure_ascii=False))
        if args.fail_on_regression and comparison["regressed"]:
            return 3

    return 0


def _summary(report: dict[str, Any]) -> dict[str, Any]:
    return {
        "dataset_version": report["dataset_version"],
        "dataset_size": report["dataset_size"],
        "mode": report["mode"],
        "is_real_model_run": report["is_real_model_run"],
        "execution_seconds": report["execution_seconds"],
        "overall": report["overall"],
        "metrics_by_check": {
            name: {
                key: value
                for key, value in aggregate.items()
                if isinstance(value, (int, float, bool, str, type(None)))
            }
            for name, aggregate in report["metrics_by_check"].items()
        },
        "failed_examples": report["failed_examples"],
    }


if __name__ == "__main__":
    raise SystemExit(main())
"""Machine-readable evaluation reports and run-to-run comparison."""

from __future__ import annotations

from typing import Any, Iterable


def _flatten(aggregates: dict[str, dict[str, Any]]) -> dict[str, float | int | bool | str | None]:
    """Flatten top-level aggregate metrics for comparison, preserving nested groups."""
    flat: dict[str, float | int | bool | str | None] = {}
    for name, aggregate in aggregates.items():
        if not isinstance(aggregate, dict):
            continue
        for key, value in aggregate.items():
            if isinstance(value, (dict, list)):
                continue
            flat[f"{name}.{key}"] = value
    return flat


def build_report(
    *,
    dataset_version: str,
    dataset_size: int,
    results: dict[str, dict[str, Any]],
    execution_seconds: float,
    mode: str,
    is_real_model_run: bool,
    dataset_valid: bool = True,
    validation_errors: Iterable[str] = (),
) -> dict[str, Any]:
    """Build a machine-readable evaluation report."""
    aggregates = {name: res for name, res in results.items() if isinstance(res, dict)}
    failed_examples: list[str] = []
    for name, aggregate in aggregates.items():
        for example_id in aggregate.get("failed_examples", []) or []:
            failed_examples.append(f"{name}:{example_id}")

    overall = {
        "total_examples": dataset_size,
        "checks_run": len(aggregates),
        "failed_checks": sum(
            1
            for aggregate in aggregates.values()
            if isinstance(aggregate, dict) and aggregate.get("failure_rate", 0) and aggregate["failure_rate"] > 0
        ),
    }

    return {
        "dataset_version": dataset_version,
        "dataset_size": dataset_size,
        "dataset_valid": dataset_valid,
        "validation_errors": list(validation_errors),
        "mode": mode,
        "is_real_model_run": is_real_model_run,
        "execution_seconds": round(execution_seconds, 3),
        "overall": overall,
        "metrics_by_check": aggregates,
        "failed_examples": failed_examples,
        "notes": [
            "Metrics are computed from the supplied inputs; no scores are invented.",
            "When is_real_model_run is false, generators/retrievers/judges are deterministic "
            "self-test doubles and scores describe the harness, not a real model benchmark.",
        ],
    }


def compare_runs(base: dict[str, Any], current: dict[str, Any]) -> dict[str, Any]:
    """Compare two reports, returning per-metric deltas and a pass/warn summary."""
    base_flat = _flatten(base.get("metrics_by_check", {}))
    current_flat = _flatten(current.get("metrics_by_check", {}))

    deltas: dict[str, float | None] = {}
    for key, current_value in current_flat.items():
        if not isinstance(current_value, (int, float)):
            continue
        base_value = base_flat.get(key)
        if isinstance(base_value, (int, float)):
            deltas[key] = round(float(current_value) - float(base_value), 6)

    improved = [key for key, delta in deltas.items() if delta and delta > 0]
    regressed = [key for key, delta in deltas.items() if delta and delta < 0]

    return {
        "base_dataset_version": base.get("dataset_version"),
        "current_dataset_version": current.get("dataset_version"),
        "metric_count": len(deltas),
        "improved": improved,
        "regressed": regressed,
        "unchanged": [key for key, delta in deltas.items() if delta == 0],
        "deltas": deltas,
        "summary": (
            f"{len(improved)} metric(s) improved, {len(regressed)} regressed, "
            f"{len(deltas) - len(improved) - len(regressed)} unchanged."
        ),
    }
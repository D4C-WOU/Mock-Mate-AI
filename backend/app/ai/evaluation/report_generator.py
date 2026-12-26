from __future__ import annotations

from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.ai.evaluation.rubric import FinalReportNarrativeOutput
from app.ai.llm.base import LLMProvider, LLMResult
from app.ai.prompts.interviewer import REPORT_SYSTEM_PROMPT, build_report_narrative_prompt


def _dedupe_preserve_order(items: list[str], *, limit: int = 12) -> list[str]:
    seen: set[str] = set()
    output: list[str] = []
    for item in items:
        cleaned = item.strip()
        key = cleaned.lower()
        if cleaned and key not in seen:
            seen.add(key)
            output.append(cleaned)
        if len(output) >= limit:
            break
    return output


def build_deterministic_report_data(
    *,
    job_title: str,
    category: str,
    difficulty: str,
    question_evaluations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build reproducible report metrics directly from persisted evaluations."""
    if not question_evaluations:
        return {
            "overall_score": Decimal("0.00"),
            "topic_performance": {
                "topics": {},
                "skills": {},
                "performance_summary": "No evaluated answers were recorded for this interview.",
                "readiness_assessment": (
                    "AI-generated estimate: Insufficient data to estimate readiness for "
                    f"{job_title}. This is not a hiring prediction."
                ),
                "question_summaries": [],
                "areas_for_improvement": [],
            },
            "strengths": [],
            "weak_areas": [],
            "missed_concepts": [],
            "study_plan": [],
        }

    overall_scores = [float(item["overall_score"]) for item in question_evaluations]
    avg_overall = Decimal(str(sum(overall_scores) / len(overall_scores))).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )

    by_topic: dict[str, list[float]] = defaultdict(list)
    by_skill: dict[str, list[float]] = defaultdict(list)
    all_strengths: list[str] = []
    all_weaknesses: list[str] = []
    all_missed: list[str] = []
    question_summaries: list[dict[str, Any]] = []

    for item in question_evaluations:
        score = float(item["overall_score"])
        topic = str(item["topic"])
        skill_label = str(item.get("skill_name") or topic)
        by_topic[topic].append(score)
        by_skill[skill_label].append(score)
        all_strengths.extend(str(s) for s in item.get("strengths", []))
        all_weaknesses.extend(str(w) for w in item.get("weaknesses", []))
        all_missed.extend(str(m) for m in item.get("missing_concepts", []))
        question_summaries.append(
            {
                "question_id": str(item["question_id"]),
                "sequence_number": item["sequence_number"],
                "topic": topic,
                "difficulty": item["difficulty"],
                "overall_score": round(score, 2),
                "missing_concepts": list(item.get("missing_concepts", [])),
            }
        )

    topic_scores = {
        topic: round(sum(scores) / len(scores), 1) for topic, scores in by_topic.items()
    }
    skill_scores = {
        skill: round(sum(scores) / len(scores), 1) for skill, scores in by_skill.items()
    }

    strongest_topics = sorted(topic_scores.items(), key=lambda pair: pair[1], reverse=True)
    weakest_topics = sorted(topic_scores.items(), key=lambda pair: pair[1])
    weak_area_labels = [
        f"{topic} ({score}/100)" for topic, score in weakest_topics if score < 75.0
    ]

    numeric_overall = float(avg_overall)
    if numeric_overall >= 80.0:
        band = "strong baseline readiness"
    elif numeric_overall >= 60.0:
        band = "developing readiness with targeted gaps"
    else:
        band = "foundational gaps requiring further practice"

    summary = (
        f"Across {len(question_evaluations)} evaluated question(s) in {category} "
        f"(starting at {difficulty}), the candidate scored {avg_overall}/100."
    )
    readiness = (
        f"AI-generated estimate: {band} for {job_title} based on rubric performance "
        f"({avg_overall}/100). This estimate is for practice guidance only and is not "
        "a guaranteed hiring prediction."
    )

    missed_deduped = _dedupe_preserve_order(all_missed, limit=15)
    study_plan = [
        {
            "topic": topic,
            "current_score": score,
            "priority": "high" if score < 55.0 else "medium",
            "recommended_focus": f"Review core concepts and trade-offs in {topic}.",
        }
        for topic, score in weakest_topics
        if score < 80.0
    ]

    return {
        "overall_score": avg_overall,
        "topic_performance": {
            "topics": topic_scores,
            "skills": skill_scores,
            "strongest_topics": [t for t, s in strongest_topics if s >= 70.0][:5],
            "performance_summary": summary,
            "readiness_assessment": readiness,
            "question_summaries": question_summaries,
            "areas_for_improvement": _dedupe_preserve_order(all_weaknesses, limit=12),
        },
        "strengths": _dedupe_preserve_order(all_strengths, limit=12),
        "weak_areas": weak_area_labels or _dedupe_preserve_order(all_weaknesses, limit=6),
        "missed_concepts": missed_deduped,
        "study_plan": study_plan,
    }


async def synthesize_report_narrative(
    provider: LLMProvider,
    *,
    job_title: str,
    category: str,
    difficulty: str,
    report_data: dict[str, Any],
) -> LLMResult[FinalReportNarrativeOutput]:
    """Optionally enrich a deterministic report with an LLM narrative summary."""
    prompt = build_report_narrative_prompt(
        job_title=job_title,
        category=category,
        difficulty=difficulty,
        overall_score=float(report_data["overall_score"]),
        topic_scores=report_data["topic_performance"]["topics"],
        strengths=report_data["strengths"],
        weak_areas=report_data["weak_areas"],
        missed_concepts=report_data["missed_concepts"],
    )
    return await provider.generate_structured(
        FinalReportNarrativeOutput,
        system_prompt=REPORT_SYSTEM_PROMPT,
        user_prompt=prompt,
        operation="generate_report_narrative",
        temperature=0.2,
    )

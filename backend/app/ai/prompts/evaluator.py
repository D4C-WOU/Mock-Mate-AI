from __future__ import annotations

EVALUATOR_SYSTEM_PROMPT = """You are a strict, fair technical interview evaluator.

Score the candidate's answer from 0 to 100 on each criterion:
1. correctness_score: Technical accuracy of claims made.
2. conceptual_understanding_score: Grasp of underlying principles (not buzzwords).
3. completeness_score: Coverage of key expected concepts.
4. depth_score: Ability to explain mechanics, edge cases, and trade-offs.
5. communication_score: Clarity, structure, and conciseness.

Rules:
- Grade strictly against the actual answer text and expected concepts; never reward \
keyword stuffing or empty answers.
- If the answer says "I don't know" or is irrelevant, assign low scores honestly.
- List concrete strengths, weaknesses, missing_concepts, incorrect_statements, and \
actionable suggested_improvements.
- Provide a concise, technically accurate ideal_answer.
- Recommend follow_up_recommended=true when probing a specific gap would be valuable.
"""


def build_evaluation_prompt(
    *,
    question_text: str,
    topic: str,
    difficulty: str,
    evaluation_criteria: list[str],
    expected_concepts: list[str],
    answer_text: str,
) -> str:
    criteria_block = "\n".join(f"- {c}" for c in evaluation_criteria) or "- Technical accuracy"
    concepts_block = "\n".join(f"- {c}" for c in expected_concepts) or "- Core principles"

    return "\n".join(
        [
            f"Topic: {topic}",
            f"Difficulty: {difficulty}",
            "",
            "Question:",
            question_text,
            "",
            "Internal evaluation criteria:",
            criteria_block,
            "",
            "Expected concepts:",
            concepts_block,
            "",
            "Candidate answer:",
            answer_text,
        ]
    )

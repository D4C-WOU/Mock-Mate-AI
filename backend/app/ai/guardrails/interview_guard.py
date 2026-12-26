from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

SUPPORTED_DIFFICULTIES: tuple[str, ...] = ("beginner", "intermediate", "advanced")

SUPPORTED_CATEGORIES: tuple[str, ...] = (
    "Python",
    "JavaScript",
    "SQL",
    "Data Structures and Algorithms",
    "Backend Development",
    "Databases",
    "Machine Learning",
    "Generative AI and LLM Engineering",
    "System Design",
)

_CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Python": ("python", "fastapi", "django", "flask", "sqlalchemy", "pytest", "pydantic"),
    "JavaScript": ("javascript", "typescript", "react", "next.js", "node.js", "express"),
    "SQL": ("sql", "postgresql", "mysql", "sqlite"),
    "Data Structures and Algorithms": ("data structures", "algorithms", "dsa", "oop"),
    "Backend Development": ("backend", "rest api", "graphql", "microservices", "websockets", "api"),
    "Databases": ("postgresql", "mysql", "mongodb", "redis", "sqlite", "pgvector", "database"),
    "Machine Learning": ("machine learning", "pytorch", "tensorflow", "pandas", "numpy", "nlp"),
    "Generative AI and LLM Engineering": (
        "rag",
        "langchain",
        "langgraph",
        "llm",
        "pgvector",
        "generative ai",
    ),
    "System Design": ("system design", "microservices", "docker", "kubernetes", "aws", "gcp"),
}

_TOKEN_RE = re.compile(r"[a-z0-9+#.]+")
_STOP_WORDS = frozenset(
    {
        "the",
        "a",
        "an",
        "is",
        "are",
        "was",
        "were",
        "in",
        "on",
        "of",
        "to",
        "for",
        "and",
        "or",
        "with",
        "how",
        "what",
        "why",
        "when",
        "can",
        "you",
        "your",
        "would",
        "explain",
        "describe",
        "difference",
        "between",
    }
)

AdaptiveAction = Literal["follow_up", "advance_topic", "complete"]


@dataclass(frozen=True, slots=True)
class AdaptiveDecision:
    action: AdaptiveAction
    next_difficulty: str
    reason: str


def normalize_difficulty(difficulty: str) -> str:
    lowered = difficulty.strip().lower()
    if lowered not in SUPPORTED_DIFFICULTIES:
        raise ValueError(
            f"Unsupported difficulty {difficulty!r}. "
            f"Choose one of: {', '.join(SUPPORTED_DIFFICULTIES)}."
        )
    return lowered


def validate_category(category: str) -> str:
    cleaned = category.strip()
    by_lower = {item.lower(): item for item in SUPPORTED_CATEGORIES}
    if cleaned.lower() not in by_lower:
        raise ValueError(
            f"Unsupported category {category!r}. "
            f"Choose one of: {', '.join(SUPPORTED_CATEGORIES)}."
        )
    return by_lower[cleaned.lower()]


def step_difficulty(current: str, delta: int) -> str:
    norm = current.lower()
    if norm not in SUPPORTED_DIFFICULTIES:
        return "intermediate"
    idx = SUPPORTED_DIFFICULTIES.index(norm)
    next_idx = max(0, min(len(SUPPORTED_DIFFICULTIES) - 1, idx + delta))
    return SUPPORTED_DIFFICULTIES[next_idx]


def select_relevant_topics(
    *,
    category: str,
    target_skills: list[str],
    missing_skills: list[str],
    resume_text: str | None = None,
    job_text: str | None = None,
    max_topics: int = 6,
) -> list[str]:
    """Select relevant technical topics grounded in JD/resume/skills."""
    topics: list[str] = []
    seen: set[str] = set()

    def _add(item: str) -> None:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            topics.append(item.strip())

    # Prioritize explicit skill gaps, then matched/target skills, then category.
    for skill in missing_skills:
        _add(skill)
    for skill in target_skills:
        _add(skill)

    combined = f"{resume_text or ''} {job_text or ''}".lower()
    for cat_name, keywords in _CATEGORY_KEYWORDS.items():
        if cat_name.lower() == category.lower() or any(kw in combined for kw in keywords):
            _add(cat_name)

    _add(category)
    return topics[:max_topics]


def _tokenize_question(text: str) -> set[str]:
    tokens: set[str] = set()
    for raw in _TOKEN_RE.findall(text.lower()):
        cleaned = raw.strip(".")
        if cleaned and cleaned not in _STOP_WORDS:
            tokens.add(cleaned)
    return tokens


def is_duplicate_question(
    candidate_text: str,
    previous_questions: list[str],
    *,
    similarity_threshold: float = 0.78,
) -> bool:
    """Detect exact or near-duplicate questions within the same interview."""
    normalized_candidate = " ".join(candidate_text.lower().split())
    candidate_tokens = _tokenize_question(candidate_text)

    for prev in previous_questions:
        normalized_prev = " ".join(prev.lower().split())
        if normalized_candidate == normalized_prev:
            return True
        prev_tokens = _tokenize_question(prev)
        if not candidate_tokens or not prev_tokens:
            continue
        union = candidate_tokens | prev_tokens
        overlap = len(candidate_tokens & prev_tokens) / len(union)
        if overlap >= similarity_threshold:
            return True
    return False


def decide_adaptive_next_step(
    *,
    latest_score: float,
    previous_scores: list[float],
    current_difficulty: str,
    questions_completed: int,
    max_questions: int,
    follow_ups_on_current_topic: int,
    max_follow_ups_per_topic: int,
    follow_up_recommended: bool,
) -> AdaptiveDecision:
    """Explainable, deterministic progression policy enforced regardless of LLM output."""
    if questions_completed >= max_questions:
        return AdaptiveDecision(
            action="complete",
            next_difficulty=current_difficulty,
            reason="Reached maximum question limit for this interview.",
        )

    can_follow_up = follow_ups_on_current_topic < max_follow_ups_per_topic
    repeated_weak = (
        latest_score < 45.0
        and len(previous_scores) >= 2
        and previous_scores[-2] < 45.0
    )

    if repeated_weak:
        return AdaptiveDecision(
            action="advance_topic",
            next_difficulty=step_difficulty(current_difficulty, -1),
            reason=(
                "Multiple low scores detected; moving to a different topic at an easier "
                "difficulty to avoid repeating the same concept."
            ),
        )

    if latest_score >= 80.0:
        next_diff = step_difficulty(current_difficulty, +1)
        if can_follow_up and follow_up_recommended:
            return AdaptiveDecision(
                action="follow_up",
                next_difficulty=next_diff,
                reason="Strong answer; probing deeper with a follow-up at higher difficulty.",
            )
        return AdaptiveDecision(
            action="advance_topic",
            next_difficulty=next_diff,
            reason="Strong answer; advancing to the next topic at higher difficulty.",
        )

    if 50.0 <= latest_score < 80.0:
        if can_follow_up:
            return AdaptiveDecision(
                action="follow_up",
                next_difficulty=current_difficulty,
                reason="Partially correct answer; asking a targeted follow-up to check gaps.",
            )
        return AdaptiveDecision(
            action="advance_topic",
            next_difficulty=current_difficulty,
            reason="Follow-up cap reached for this topic; advancing to the next topic.",
        )

    # Weak answer (< 50): simplify and either clarify once or move to another topic.
    easier = step_difficulty(current_difficulty, -1)
    if can_follow_up and follow_ups_on_current_topic == 0 and follow_up_recommended:
        return AdaptiveDecision(
            action="follow_up",
            next_difficulty=easier,
            reason="Weak answer; asking one simpler clarifying follow-up.",
        )
    return AdaptiveDecision(
        action="advance_topic",
        next_difficulty=easier,
        reason="Weak answer; moving to a new topic at reduced difficulty.",
    )

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SkillDefinition:
    name: str
    normalized_name: str
    category: str
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ExtractedSkill:
    name: str
    normalized_name: str
    category: str
    evidence_text: str


@dataclass(frozen=True, slots=True)
class ExtractedSkillRequirement:
    name: str
    normalized_name: str
    category: str
    requirement_type: str
    priority: str
    evidence_text: str


@dataclass(frozen=True, slots=True)
class SkillGapItem:
    skill_name: str
    normalized_name: str
    requirement_type: str
    priority: str
    evidence_text: str | None = None


@dataclass(frozen=True, slots=True)
class SkillGapResult:
    matched_skills: list[SkillGapItem]
    missing_required_skills: list[SkillGapItem]
    missing_preferred_skills: list[SkillGapItem]
    match_percentage: float


SKILL_CATALOG: tuple[SkillDefinition, ...] = (
    # Languages
    SkillDefinition("Python", "python", "language", ("python3",)),
    SkillDefinition("JavaScript", "javascript", "language", ("js",)),
    SkillDefinition("TypeScript", "typescript", "language", ("ts",)),
    SkillDefinition("Java", "java", "language"),
    SkillDefinition("C++", "c++", "language", ("cpp",)),
    SkillDefinition("C#", "c#", "language", ("csharp",)),
    SkillDefinition("Go", "go", "language", ("golang",)),
    SkillDefinition("Rust", "rust", "language"),
    SkillDefinition("SQL", "sql", "language"),
    SkillDefinition("HTML", "html", "language", ("html5",)),
    SkillDefinition("CSS", "css", "language", ("css3",)),
    # Frameworks & libraries
    SkillDefinition("FastAPI", "fastapi", "framework"),
    SkillDefinition("Django", "django", "framework"),
    SkillDefinition("Flask", "flask", "framework"),
    SkillDefinition("React", "react", "framework", ("reactjs", "react.js")),
    SkillDefinition("Next.js", "next.js", "framework", ("nextjs",)),
    SkillDefinition("Node.js", "node.js", "framework", ("nodejs",)),
    SkillDefinition("Express", "express", "framework", ("expressjs", "express.js")),
    SkillDefinition("Spring Boot", "spring boot", "framework", ("springboot",)),
    SkillDefinition("Tailwind CSS", "tailwind css", "framework", ("tailwindcss", "tailwind")),
    SkillDefinition("SQLAlchemy", "sqlalchemy", "framework"),
    SkillDefinition("Alembic", "alembic", "framework"),
    SkillDefinition("Pydantic", "pydantic", "framework"),
    SkillDefinition("pytest", "pytest", "testing"),
    # Databases & caching
    SkillDefinition("PostgreSQL", "postgresql", "database", ("postgres", "psql")),
    SkillDefinition("MySQL", "mysql", "database"),
    SkillDefinition("SQLite", "sqlite", "database"),
    SkillDefinition("MongoDB", "mongodb", "database", ("mongo",)),
    SkillDefinition("Redis", "redis", "database"),
    SkillDefinition("pgvector", "pgvector", "database"),
    # Cloud & DevOps
    SkillDefinition("Docker", "docker", "devops"),
    SkillDefinition("Kubernetes", "kubernetes", "devops", ("k8s",)),
    SkillDefinition("AWS", "aws", "cloud", ("amazon web services",)),
    SkillDefinition("GCP", "gcp", "cloud", ("google cloud", "google cloud platform")),
    SkillDefinition("Azure", "azure", "cloud", ("microsoft azure",)),
    SkillDefinition("Linux", "linux", "devops"),
    SkillDefinition("Git", "git", "tooling"),
    SkillDefinition("GitHub Actions", "github actions", "devops"),
    SkillDefinition("CI/CD", "ci/cd", "devops", ("cicd",)),
    # Architecture & APIs
    SkillDefinition("REST API", "rest api", "architecture", ("restful", "rest apis")),
    SkillDefinition("GraphQL", "graphql", "architecture"),
    SkillDefinition("Microservices", "microservices", "architecture"),
    SkillDefinition("System Design", "system design", "architecture"),
    SkillDefinition("WebSockets", "websockets", "architecture", ("websocket",)),
    # Data & AI
    SkillDefinition("Machine Learning", "machine learning", "ai"),
    SkillDefinition("NLP", "nlp", "ai", ("natural language processing",)),
    SkillDefinition("RAG", "rag", "ai", ("retrieval augmented generation",)),
    SkillDefinition("LangChain", "langchain", "ai"),
    SkillDefinition("LangGraph", "langgraph", "ai"),
    SkillDefinition("PyTorch", "pytorch", "ai"),
    SkillDefinition("TensorFlow", "tensorflow", "ai"),
    SkillDefinition("Pandas", "pandas", "data"),
    SkillDefinition("NumPy", "numpy", "data"),
    # CS Fundamentals
    SkillDefinition("Data Structures", "data structures", "fundamentals", ("dsa",)),
    SkillDefinition("Algorithms", "algorithms", "fundamentals"),
    SkillDefinition("OOP", "oop", "fundamentals", ("object-oriented programming",)),
)

_PREFERRED_MARKERS = re.compile(
    r"\b(preferred|nice[\s-]?to[\s-]?have|bonus|plus|optional|good to have|familiarity with)\b",
    re.IGNORECASE,
)


def _compile_skill_pattern(skill: SkillDefinition) -> re.Pattern[str]:
    terms = sorted((skill.name, *skill.aliases), key=len, reverse=True)
    escaped = [re.escape(term) for term in terms]
    # Use non-word lookarounds so symbols like C++, C#, Node.js, CI/CD match accurately.
    joined = "|".join(escaped)
    return re.compile(rf"(?<![A-Za-z0-9_])(?:{joined})(?![A-Za-z0-9_])", re.IGNORECASE)


_COMPILED_PATTERNS: tuple[tuple[SkillDefinition, re.Pattern[str]], ...] = tuple(
    (skill, _compile_skill_pattern(skill)) for skill in SKILL_CATALOG
)


def normalize_skill_name(name: str) -> str:
    return " ".join(name.strip().lower().split())


def _extract_evidence_snippet(text: str, start: int, end: int, window: int = 60) -> str:
    line_start = text.rfind("\n", 0, start)
    line_end = text.find("\n", end)
    if line_start == -1:
        line_start = 0
    else:
        line_start += 1
    if line_end == -1:
        line_end = len(text)

    snippet = text[line_start:line_end].strip()
    if len(snippet) <= window * 2:
        return snippet
    left = max(start - window, line_start)
    right = min(end + window, line_end)
    return text[left:right].strip()


def extract_skills_from_text(text: str) -> list[ExtractedSkill]:
    """Deterministically extract canonical technical skills and evidence snippets."""
    if not text or not text.strip():
        return []

    found: list[ExtractedSkill] = []
    seen: set[str] = set()

    for skill, pattern in _COMPILED_PATTERNS:
        if skill.normalized_name in seen:
            continue
        match = pattern.search(text)
        if match is None:
            continue
        # For ambiguous short English word "go", require uppercase "Go" or explicit "golang".
        if skill.normalized_name == "go" and match.group(0) == "go":
            uppercase_match = re.search(r"(?<![A-Za-z0-9_])(?:Go|golang)(?![A-Za-z0-9_])", text)
            if uppercase_match is None:
                continue
            match = uppercase_match

        evidence = _extract_evidence_snippet(text, match.start(), match.end())
        found.append(
            ExtractedSkill(
                name=skill.name,
                normalized_name=skill.normalized_name,
                category=skill.category,
                evidence_text=evidence,
            )
        )
        seen.add(skill.normalized_name)

    return found


def classify_requirement_priority(evidence_text: str) -> tuple[str, str]:
    """Infer ``(requirement_type, priority)`` from the line mentioning a skill."""
    if _PREFERRED_MARKERS.search(evidence_text):
        return "preferred", "low"
    return "required", "high"


def extract_job_skill_requirements(raw_text: str) -> list[ExtractedSkillRequirement]:
    """Extract structured skill requirements from a job description text."""
    extracted = extract_skills_from_text(raw_text)
    requirements: list[ExtractedSkillRequirement] = []
    for item in extracted:
        req_type, priority = classify_requirement_priority(item.evidence_text)
        requirements.append(
            ExtractedSkillRequirement(
                name=item.name,
                normalized_name=item.normalized_name,
                category=item.category,
                requirement_type=req_type,
                priority=priority,
                evidence_text=item.evidence_text,
            )
        )
    return requirements


def compute_skill_gap(
    candidate_normalized_skills: set[str],
    requirements: list[SkillGapItem],
) -> SkillGapResult:
    """Compare candidate skills against job skill requirements."""
    matched: list[SkillGapItem] = []
    missing_required: list[SkillGapItem] = []
    missing_preferred: list[SkillGapItem] = []

    for req in requirements:
        if req.normalized_name in candidate_normalized_skills:
            matched.append(req)
        elif req.requirement_type == "preferred":
            missing_preferred.append(req)
        else:
            missing_required.append(req)

    total_required = sum(1 for r in requirements if r.requirement_type != "preferred")
    if total_required > 0:
        matched_required = sum(1 for r in matched if r.requirement_type != "preferred")
        match_percentage = round((matched_required / total_required) * 100, 1)
    elif requirements:
        match_percentage = round((len(matched) / len(requirements)) * 100, 1)
    else:
        match_percentage = 0.0

    return SkillGapResult(
        matched_skills=matched,
        missing_required_skills=missing_required,
        missing_preferred_skills=missing_preferred,
        match_percentage=match_percentage,
    )

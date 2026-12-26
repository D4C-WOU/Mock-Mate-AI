"""Build the version-controlled golden evaluation dataset.

This script generates ``evals/datasets/golden_dataset.json``. The resulting JSON
is the reviewable artifact committed to the repository; this generator exists so
the dataset can be reproduced or extended deterministically.

IMPORTANT: the examples are representative, technically grounded items authored
for regression measurement. They are NOT expert-validated and contain no
candidate personal information. Each example records ``expert_validated: false``.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

DATASET_VERSION = "1.0.0"
OUTPUT_PATH = Path(__file__).resolve().parent / "golden_dataset.json"

CATEGORIES = [
    "python",
    "javascript",
    "sql",
    "data_structures_algorithms",
    "backend",
    "rest_apis",
    "database_concepts",
    "machine_learning",
    "generative_ai",
    "rag",
    "llm_fundamentals",
]

DIFFICULTIES = ["beginner", "intermediate", "advanced"]


def _qg(
    *,
    example_id: str,
    category: str,
    difficulty: str,
    question: str,
    topic: str,
    expected_concepts: list[str],
    evaluation_criteria: list[str],
    expected_answer_characteristics: list[str],
) -> dict:
    return {
        "id": example_id,
        "type": "question_generation",
        "category": category,
        "difficulty": difficulty,
        "question": question,
        "topic": topic,
        "expected_concepts": expected_concepts,
        "evaluation_criteria": evaluation_criteria,
        "expected_answer_characteristics": expected_answer_characteristics,
        "source_context": None,
        "expert_validated": False,
    }


def _ae(
    *,
    example_id: str,
    category: str,
    difficulty: str,
    question: str,
    topic: str,
    candidate_answer: str,
    reference_quality: str,
    expected_overall_band: str,
    expected_concepts: list[str],
    evaluation_criteria: list[str],
) -> dict:
    return {
        "id": example_id,
        "type": "answer_eval",
        "category": category,
        "difficulty": difficulty,
        "question": question,
        "topic": topic,
        "candidate_answer": candidate_answer,
        "reference_quality": reference_quality,
        "expected_overall_band": expected_overall_band,
        "expected_concepts": expected_concepts,
        "evaluation_criteria": evaluation_criteria,
        "source_context": None,
        "expert_validated": False,
    }


def _rag(
    *,
    example_id: str,
    category: str,
    difficulty: str,
    query: str,
    source_title: str,
    source_text: str,
    relevant_snippet: str,
    expected_concepts: list[str],
    evaluation_criteria: list[str],
) -> dict:
    return {
        "id": example_id,
        "type": "rag",
        "category": category,
        "difficulty": difficulty,
        "query": query,
        "source_title": source_title,
        "source_text": source_text,
        "relevant_snippet": relevant_snippet,
        "expected_concepts": expected_concepts,
        "evaluation_criteria": evaluation_criteria,
        "source_context": source_text,
        "expert_validated": False,
    }


def build_examples() -> list[dict]:
    examples: list[dict] = []
    counter = 0

    def nid(prefix: str) -> str:
        nonlocal counter
        counter += 1
        return f"{prefix}-{counter:03d}"

    # Python
    examples.append(_qg(
        example_id=nid("python"), category="python", difficulty="beginner",
        question="What is the difference between a list and a tuple in Python?",
        topic="python-collections",
        expected_concepts=["mutable", "immutable", "ordered", "use cases"],
        evaluation_criteria=["correctness", "clarity", "appropriate example"],
        expected_answer_characteristics=["states lists are mutable and tuples immutable", "gives a practical use case for each", "notes hashing/immutability benefits of tuples"],
    ))
    examples.append(_qg(
        example_id=nid("python"), category="python", difficulty="intermediate",
        question="Explain the GIL and how it affects multithreaded CPU-bound Python code.",
        topic="python-concurrency",
        expected_concepts=["GIL", "CPython", "threads", "CPU-bound", "alternatives"],
        evaluation_criteria=["correctness", "depth", "practical implications"],
        expected_answer_characteristics=["defines the GIL accurately", "explains CPU-bound vs I/O-bound implications", "mentions multiprocessing or native extensions as workarounds"],
    ))
    examples.append(_qg(
        example_id=nid("python"), category="python", difficulty="advanced",
        question="How does the CPython memory management system (refcounting plus a cyclic garbage collector) work, and what are its limitations?",
        topic="python-memory",
        expected_concepts=["reference counting", "cyclic GC", "generational", "limitations", "memory leaks"],
        evaluation_criteria=["correctness", "depth", "trade-offs"],
        expected_answer_characteristics=["explains refcounting and cycle collection", "notes GC pauses and limitations", "discusses leaks from cycles or references"],
    ))

    # JavaScript
    examples.append(_qg(
        example_id=nid("javascript"), category="javascript", difficulty="beginner",
        question="What is the difference between let, const, and var in JavaScript?",
        topic="javascript-scope",
        expected_concepts=["scope", "hoisting", "reassignment", "block scope"],
        evaluation_criteria=["correctness", "clarity", "examples"],
        expected_answer_characteristics=["explains block scope for let/const", "notes var function scope and hoisting", "states const prevents rebinding not mutation"],
    ))
    examples.append(_qg(
        example_id=nid("javascript"), category="javascript", difficulty="intermediate",
        question="Explain the event loop and how promises interact with microtasks and macrotasks.",
        topic="javascript-event-loop",
        expected_concepts=["event loop", "microtask", "macrotask", "promise", "call stack"],
        evaluation_criteria=["correctness", "depth", "ordering accuracy"],
        expected_answer_characteristics=["describes the event loop and queues", "correctly orders microtasks before macrotasks", "explains promise callback timing"],
    ))
    examples.append(_qg(
        example_id=nid("javascript"), category="javascript", difficulty="advanced",
        question="How does JavaScript's prototype chain work and how does class syntax map to prototypal inheritance?",
        topic="javascript-prototypes",
        expected_concepts=["prototype", "prototype chain", "inheritance", "class syntax", "[[Prototype]]"],
        evaluation_criteria=["correctness", "depth", "accuracy"],
        expected_answer_characteristics=["explains the prototype chain", "maps class syntax to prototypes", "notes property lookup behavior"],
    ))

    # SQL
    examples.append(_qg(
        example_id=nid("sql"), category="sql", difficulty="beginner",
        question="What is the difference between INNER JOIN and LEFT JOIN?",
        topic="sql-joins",
        expected_concepts=["INNER JOIN", "LEFT JOIN", "matching rows", "NULL padding"],
        evaluation_criteria=["correctness", "clarity", "example"],
        expected_answer_characteristics=["describes inner join returning matches only", "describes left join preserving left rows with NULLs", "gives a concrete example"],
    ))
    examples.append(_qg(
        example_id=nid("sql"), category="sql", difficulty="intermediate",
        question="How do indexes improve query performance and what are the trade-offs of adding too many indexes?",
        topic="sql-indexes",
        expected_concepts=["index", "B-tree", "read speed", "write overhead", "storage"],
        evaluation_criteria=["correctness", "depth", "trade-offs"],
        expected_answer_characteristics=["explains index lookup speed", "notes write/storage costs", "discusses over-indexing drawbacks"],
    ))
    examples.append(_qg(
        example_id=nid("sql"), category="sql", difficulty="advanced",
        question="Explain transaction isolation levels and the anomalies each can permit.",
        topic="sql-isolation",
        expected_concepts=["isolation level", "dirty read", "non-repeatable read", "phantom read", "serializability"],
        evaluation_criteria=["correctness", "depth", "precision"],
        expected_answer_characteristics=["lists isolation levels", "maps anomalies to levels", "explains trade-offs and locking/MVCC"],
    ))

    # Data structures and algorithms
    examples.append(_qg(
        example_id=nid("dsa"), category="data_structures_algorithms", difficulty="beginner",
        question="What is the time complexity of binary search and what precondition does it require?",
        topic="algorithms-binary-search",
        expected_concepts=["O(log n)", "sorted input", "divide and conquer"],
        evaluation_criteria=["correctness", "clarity", "precondition"],
        expected_answer_characteristics=["states O(log n)", "requires sorted data", "describes halving the search space"],
    ))
    examples.append(_qg(
        example_id=nid("dsa"), category="data_structures_algorithms", difficulty="intermediate",
        question="Compare hash tables and balanced binary search trees for lookup, insertion, and ordered traversal.",
        topic="dsa-hash-vs-tree",
        expected_concepts=["hash table", "balanced tree", "O(1) average", "O(log n)", "ordering"],
        evaluation_criteria=["correctness", "depth", "trade-offs"],
        expected_answer_characteristics=["contrasts average vs worst case", "notes ordering/in-order traversal for trees", "discusses memory and use cases"],
    ))
    examples.append(_qg(
        example_id=nid("dsa"), category="data_structures_algorithms", difficulty="advanced",
        question="How does dynamic programming differ from greedy algorithms, and when can a greedy approach be incorrect?",
        topic="dsa-dp-vs-greedy",
        expected_concepts=["dynamic programming", "greedy", "optimal substructure", "greedy choice property", "counterexamples"],
        evaluation_criteria=["correctness", "depth", "examples"],
        expected_answer_characteristics=["defines optimal substructure and greedy choice", "gives a counterexample where greedy fails", "explains memoization/tabulation"],
    ))

    # Backend
    examples.append(_qg(
        example_id=nid("backend"), category="backend", difficulty="beginner",
        question="What is the request-response lifecycle of a typical REST backend service?",
        topic="backend-lifecycle",
        expected_concepts=["request", "server", "routing", "business logic", "response"],
        evaluation_criteria=["correctness", "clarity", "end-to-end coverage"],
        expected_answer_characteristics=["describes client request to server handling to response", "mentions routing and middleware", "covers status codes and error handling"],
    ))
    examples.append(_qg(
        example_id=nid("backend"), category="backend", difficulty="intermediate",
        question="How would you design idempotent retry logic for a client calling a payment API?",
        topic="backend-idempotency",
        expected_concepts=["idempotency", "retry", "key", "duplicate prevention", "timeouts"],
        evaluation_criteria=["correctness", "depth", "practical design"],
        expected_answer_characteristics=["explains idempotency keys", "describes duplicate detection", "covers backoff and safe retry conditions"],
    ))
    examples.append(_qg(
        example_id=nid("backend"), category="backend", difficulty="advanced",
        question="Design a horizontally scalable background job system with reliable retries and observability.",
        topic="backend-job-system",
        expected_concepts=["queue", "worker", "at-least-once", "deduplication", "observability", "backpressure"],
        evaluation_criteria=["correctness", "depth", "design quality", "trade-offs"],
        expected_answer_characteristics=["proposes queue/workers", "addresses delivery semantics and dedup", "covers retries, backoff, and observability"],
    ))

    # REST APIs
    examples.append(_qg(
        example_id=nid("rest"), category="rest_apis", difficulty="beginner",
        question="What distinguishes a RESTful API from a simple RPC-style HTTP API?",
        topic="rest-restliness",
        expected_concepts=["resources", "HTTP methods", "statelessness", "representations", "uniform interface"],
        evaluation_criteria=["correctness", "clarity", "examples"],
        expected_answer_characteristics=["explains resources and uniform interface", "maps to HTTP methods/status codes", "notes statelessness"],
    ))
    examples.append(_qg(
        example_id=nid("rest"), category="rest_apis", difficulty="intermediate",
        question="How should pagination, filtering, and versioning be designed for a public REST API?",
        topic="rest-api-design",
        expected_concepts=["pagination", "cursor vs offset", "filtering", "versioning", "backward compatibility"],
        evaluation_criteria=["correctness", "depth", "trade-offs"],
        expected_answer_characteristics=["compares offset and cursor pagination", "describes filtering conventions", "explains versioning strategies"],
    ))
    examples.append(_qg(
        example_id=nid("rest"), category="rest_apis", difficulty="advanced",
        question="How do you prevent and handle cascading failures and overload in a distributed REST API?",
        topic="rest-resilience",
        expected_concepts=["timeouts", "circuit breaker", "backpressure", "retry with backoff", "bulkhead"],
        evaluation_criteria=["correctness", "depth", "design quality"],
        expected_answer_characteristics=["covers timeouts and circuit breakers", "describes backpressure and bulkheads", "explains safe retry with backoff"],
    ))

    # Database concepts
    examples.append(_qg(
        example_id=nid("db"), category="database_concepts", difficulty="beginner",
        question="What is a database index and when does it help or hurt?",
        topic="db-index-basics",
        expected_concepts=["index", "lookup speed", "write cost", "storage"],
        evaluation_criteria=["correctness", "clarity", "trade-offs"],
        expected_answer_characteristics=["explains index as a lookup structure", "notes faster reads and slower writes", "mentions storage"],
    ))
    examples.append(_qg(
        example_id=nid("db"), category="database_concepts", difficulty="intermediate",
        question="Explain normalization and denormalization and when each is appropriate.",
        topic="db-normalization",
        expected_concepts=["normalization", "denormalization", "redundancy", "integrity", "performance"],
        evaluation_criteria=["correctness", "depth", "trade-offs"],
        expected_answer_characteristics=["defines normal forms/purpose", "explains denormalization for read performance", "notes integrity/complexity trade-offs"],
    ))
    examples.append(_qg(
        example_id=nid("db"), category="database_concepts", difficulty="advanced",
        question="How do concurrency control mechanisms (locking vs MVCC) affect correctness and performance in a relational database?",
        topic="db-concurrency",
        expected_concepts=["locking", "MVCC", "isolation", "deadlocks", "performance"],
        evaluation_criteria=["correctness", "depth", "trade-offs"],
        expected_answer_characteristics=["contrasts locking and MVCC", "explains correctness guarantees", "notes deadlock and performance implications"],
    ))

    # Machine learning
    examples.append(_qg(
        example_id=nid("ml"), category="machine_learning", difficulty="beginner",
        question="What is the difference between supervised and unsupervised learning?",
        topic="ml-supervised-unsupervised",
        expected_concepts=["supervised", "unsupervised", "labeled data", "goals"],
        evaluation_criteria=["correctness", "clarity", "examples"],
        expected_answer_characteristics=["contrasts labeled vs unlabeled data", "gives example task types", "notes evaluation differences"],
    ))
    examples.append(_qg(
        example_id=nid("ml"), category="machine_learning", difficulty="intermediate",
        question="Explain overfitting and regularization, and how cross-validation helps detect it.",
        topic="ml-overfitting",
        expected_concepts=["overfitting", "regularization", "cross-validation", "generalization", "bias-variance"],
        evaluation_criteria=["correctness", "depth", "practicality"],
        expected_answer_characteristics=["defines overfitting and generalization", "explains regularization techniques", "describes cross-validation role"],
    ))
    examples.append(_qg(
        example_id=nid("ml"), category="machine_learning", difficulty="advanced",
        question="How do precision, recall, and F1 interact, and when would you optimize for one over the other?",
        topic="ml-metrics",
        expected_concepts=["precision", "recall", "F1", "confusion matrix", "class imbalance", "cost-sensitive"],
        evaluation_criteria=["correctness", "depth", "applied judgment"],
        expected_answer_characteristics=["defines the metrics via confusion matrix", "explains the precision-recall trade-off", "gives scenarios favoring each"],
    ))

    # Generative AI
    examples.append(_qg(
        example_id=nid("genai"), category="generative_ai", difficulty="beginner",
        question="What is a language model and what does it mean that it generates text probabilistically?",
        topic="genai-language-models",
        expected_concepts=["language model", "probability", "next token", "generation"],
        evaluation_criteria=["correctness", "clarity", "intuition"],
        expected_answer_characteristics=["explains next-token prediction", "describes probabilistic sampling", "notes it does not retrieve facts by default"],
    ))
    examples.append(_qg(
        example_id=nid("genai"), category="generative_ai", difficulty="intermediate",
        question="How do temperature and top-p sampling affect generated output quality and diversity?",
        topic="genai-sampling",
        expected_concepts=["temperature", "top-p", "sampling", "diversity", "coherence"],
        evaluation_criteria=["correctness", "depth", "trade-offs"],
        expected_answer_characteristics=["explains temperature effect", "explains top-p nucleus sampling", "notes quality/diversity trade-off"],
    ))
    examples.append(_qg(
        example_id=nid("genai"), category="generative_ai", difficulty="advanced",
        question="Explain hallucination in large language models and practical mitigation strategies at inference time.",
        topic="genai-hallucination",
        expected_concepts=["hallucination", "grounding", "RAG", "verification", "calibration"],
        evaluation_criteria=["correctness", "depth", "practical mitigation"],
        expected_answer_characteristics=["defines hallucination causes", "describes grounding/RAG/verification", "notes limits of mitigation"],
    ))

    # RAG
    examples.append(_qg(
        example_id=nid("rag"), category="rag", difficulty="beginner",
        question="What is retrieval-augmented generation and what problem does it solve?",
        topic="rag-basics",
        expected_concepts=["RAG", "retrieval", "generation", "knowledge", "context"],
        evaluation_criteria=["correctness", "clarity", "problem framing"],
        expected_answer_characteristics=["defines RAG", "explains retrieval then generation", "notes grounding/freshness benefits"],
    ))
    examples.append(_qg(
        example_id=nid("rag"), category="rag", difficulty="intermediate",
        question="Compare dense vector retrieval and keyword (BM25/lexical) retrieval and when each is preferable.",
        topic="rag-sparse-dense",
        expected_concepts=["dense retrieval", "embeddings", "lexical/BM25", "semantic match", "exact terms"],
        evaluation_criteria=["correctness", "depth", "trade-offs"],
        expected_answer_characteristics=["contrasts semantic vs lexical matching", "notes strengths/weaknesses", "mentions hybrid retrieval"],
    ))
    examples.append(_qg(
        example_id=nid("rag"), category="rag", difficulty="advanced",
        question="How would you evaluate a RAG pipeline end to end, covering retrieval and generation quality?",
        topic="rag-evaluation",
        expected_concepts=["retrieval metrics", "generation metrics", "groundedness", "relevance", "evaluation set"],
        evaluation_criteria=["correctness", "depth", "evaluation design"],
        expected_answer_characteristics=["separates retrieval and generation metrics", "mentions groundedness/relevance", "describes a labeled evaluation set"],
    ))

    # LLM fundamentals
    examples.append(_qg(
        example_id=nid("llm"), category="llm_fundamentals", difficulty="beginner",
        question="What is a token in the context of language models?",
        topic="llm-tokens",
        expected_concepts=["token", "tokenization", "model input", "cost"],
        evaluation_criteria=["correctness", "clarity"],
        expected_answer_characteristics=["explains tokens as model units", "notes tokenization", "links to cost/context"],
    ))
    examples.append(_qg(
        example_id=nid("llm"), category="llm_fundamentals", difficulty="intermediate",
        question="Explain what a context window is and its practical implications for long-document tasks.",
        topic="llm-context-window",
        expected_concepts=["context window", "attention", "limits", "truncation", "cost"],
        evaluation_criteria=["correctness", "depth", "practical implications"],
        expected_answer_characteristics=["defines context window", "explains limits/truncation", "notes cost and long-context strategies"],
    ))
    examples.append(_qg(
        example_id=nid("llm"), category="llm_fundamentals", difficulty="advanced",
        question="How do function calling / tool use and structured output differ from plain free-form generation?",
        topic="llm-tool-use",
        expected_concepts=["function calling", "tool use", "structured output", "schema", "reliability"],
        evaluation_criteria=["correctness", "depth", "accuracy"],
        expected_answer_characteristics=["explains tool/structured outputs", "notes schema enforcement", "contrast with free-form and reliability implications"],
    ))

    # Additional Python
    examples.append(_qg(
        example_id=nid("python"), category="python", difficulty="beginner",
        question="What is a virtual environment in Python and why is it used?",
        topic="python-virtualenv",
        expected_concepts=["virtual environment", "isolated dependencies", "pip", "reproducibility"],
        evaluation_criteria=["correctness", "clarity", "practical use"],
        expected_answer_characteristics=["explains isolated dependency environments", "notes per-project packages", "mentions reproducibility"],
    ))
    examples.append(_qg(
        example_id=nid("python"), category="python", difficulty="intermediate",
        question="Explain mutable default arguments in Python and why they are a common bug.",
        topic="python-mutable-default",
        expected_concepts=["mutable default", "function definition", "shared state", "None pattern"],
        evaluation_criteria=["correctness", "depth", "bug identification"],
        expected_answer_characteristics=["explains defaults evaluated once", "describes shared mutable state bug", "shows None sentinel pattern"],
    ))
    examples.append(_qg(
        example_id=nid("python"), category="python", difficulty="advanced",
        question="How do Python descriptors and the descriptor protocol enable attributes like methods and properties?",
        topic="python-descriptors",
        expected_concepts=["descriptor", "__get__", "__set__", "protocol", "properties"],
        evaluation_criteria=["correctness", "depth", "accuracy"],
        expected_answer_characteristics=["explains the descriptor protocol", "connects to properties/methods", "notes precedence and use cases"],
    ))

    # Additional JavaScript
    examples.append(_qg(
        example_id=nid("javascript"), category="javascript", difficulty="beginner",
        question="What is the difference between null and undefined in JavaScript?",
        topic="javascript-null-undefined",
        expected_concepts=["null", "undefined", "intentional absence", "unset"],
        evaluation_criteria=["correctness", "clarity", "examples"],
        expected_answer_characteristics=["distinguishes null vs undefined", "explains when each occurs", "notes comparison behavior"],
    ))
    examples.append(_qg(
        example_id=nid("javascript"), category="javascript", difficulty="intermediate",
        question="How does closure work in JavaScript and what is a practical use case?",
        topic="javascript-closures",
        expected_concepts=["closure", "scope", "lexical environment", "encapsulation"],
        evaluation_criteria=["correctness", "depth", "use case"],
        expected_answer_characteristics=["defines closure over lexical scope", "explains retained variables", "gives a practical use case"],
    ))
    examples.append(_qg(
        example_id=nid("javascript"), category="javascript", difficulty="advanced",
        question="Explain the differences between call, apply, and bind in JavaScript.",
        topic="javascript-this-binding",
        expected_concepts=["call", "apply", "bind", "this", "partial application"],
        evaluation_criteria=["correctness", "depth", "accuracy"],
        expected_answer_characteristics=["contrasts call/apply/bind", "explains this binding", "notes partial application with bind"],
    ))

    # Additional SQL
    examples.append(_qg(
        example_id=nid("sql"), category="sql", difficulty="beginner",
        question="What is the purpose of the SQL WHERE clause versus the HAVING clause?",
        topic="sql-where-having",
        expected_concepts=["WHERE", "HAVING", "filtering", "aggregates"],
        evaluation_criteria=["correctness", "clarity", "precision"],
        expected_answer_characteristics=["explains WHERE filters rows before grouping", "explains HAVING filters groups after aggregation", "notes ordering"],
    ))
    examples.append(_qg(
        example_id=nid("sql"), category="sql", difficulty="intermediate",
        question="How does a SQL query execution order differ from the order it is written in?",
        topic="sql-execution-order",
        expected_concepts=["logical order", "FROM", "WHERE", "GROUP BY", "HAVING", "SELECT", "ORDER BY"],
        evaluation_criteria=["correctness", "depth", "accuracy"],
        expected_answer_characteristics=["states logical processing order", "explains WHERE before GROUP BY", "explains ORDER BY last and SELECT alias caveats"],
    ))
    examples.append(_qg(
        example_id=nid("sql"), category="sql", difficulty="advanced",
        question="Explain window functions versus GROUP BY and when a window function is the better choice.",
        topic="sql-window-functions",
        expected_concepts=["window functions", "OVER", "GROUP BY", "aggregate", "retain rows"],
        evaluation_criteria=["correctness", "depth", "design judgment"],
        expected_answer_characteristics=["explains OVER/window framing", "notes GROUP BY collapses rows", "gives a case where windows are better"],
    ))

    # Additional DSA
    examples.append(_qg(
        example_id=nid("dsa"), category="data_structures_algorithms", difficulty="beginner",
        question="What is the difference between an array and a linked list?",
        topic="dsa-array-linkedlist",
        expected_concepts=["array", "linked list", "contiguous memory", "insertion", "access"],
        evaluation_criteria=["correctness", "clarity", "trade-offs"],
        expected_answer_characteristics=["contrasts contiguous vs linked storage", "notes random access vs insertion costs", "gives use cases"],
    ))
    examples.append(_qg(
        example_id=nid("dsa"), category="data_structures_algorithms", difficulty="intermediate",
        question="How does quicksort work and what affects its worst-case performance?",
        topic="dsa-quicksort",
        expected_concepts=["quicksort", "partitioning", "divide and conquer", "pivot", "O(n log n)", "O(n^2)"],
        evaluation_criteria=["correctness", "depth", "worst-case analysis"],
        expected_answer_characteristics=["explains partitioning and recursion", "gives average complexity", "explains worst-case pivot issues and mitigation"],
    ))
    examples.append(_qg(
        example_id=nid("dsa"), category="data_structures_algorithms", difficulty="advanced",
        question="How does Dijkstra's algorithm work and what are its assumptions and limitations?",
        topic="dsa-dijkstra",
        expected_concepts=["Dijkstra", "shortest path", "non-negative weights", "priority queue", "greedy"],
        evaluation_criteria=["correctness", "depth", "limitations"],
        expected_answer_characteristics=["explains relaxation and priority queue", "requires non-negative weights", "notes limitations vs negative weights/Bellman-Ford"],
    ))

    # Additional backend
    examples.append(_qg(
        example_id=nid("backend"), category="backend", difficulty="beginner",
        question="What is the difference between authentication and authorization?",
        topic="backend-authn-authz",
        expected_concepts=["authentication", "authorization", "identity", "permissions"],
        evaluation_criteria=["correctness", "clarity", "examples"],
        expected_answer_characteristics=["distinguishes who you are vs what you may do", "gives examples", "notes ordering"],
    ))
    examples.append(_qg(
        example_id=nid("backend"), category="backend", difficulty="intermediate",
        question="How would you implement secure password storage and verification in a backend?",
        topic="backend-password-storage",
        expected_concepts=["hashing", "salt", "Argon2/bcrypt", "never plaintext", "verification"],
        evaluation_criteria=["correctness", "depth", "security accuracy"],
        expected_answer_characteristics=["recommends a slow password hash", "explains salting", "notes never store plaintext and use constant-time verification"],
    ))
    examples.append(_qg(
        example_id=nid("backend"), category="backend", difficulty="advanced",
        question="Design a rate-limiting and abuse-prevention strategy for a public API.",
        topic="backend-rate-limiting",
        expected_concepts=["rate limit", "throttling", "quota", "keying", "response codes", "fairness"],
        evaluation_criteria=["correctness", "depth", "design quality"],
        expected_answer_characteristics=["describes limiting by key/route", "covers quotas and windows", "notes 429/retry headers and fairness"],
    ))

    # Additional REST APIs
    examples.append(_qg(
        example_id=nid("rest"), category="rest_apis", difficulty="beginner",
        question="What are HTTP status code families and what do 2xx, 4xx, and 5xx generally indicate?",
        topic="rest-status-codes",
        expected_concepts=["status codes", "2xx success", "4xx client error", "5xx server error"],
        evaluation_criteria=["correctness", "clarity", "accuracy"],
        expected_answer_characteristics=["explains the families", "gives example codes", "notes client vs server responsibility"],
    ))
    examples.append(_qg(
        example_id=nid("rest"), category="rest_apis", difficulty="intermediate",
        question="How should errors and validation failures be represented in a REST API response?",
        topic="rest-error-handling",
        expected_concepts=["error response", "status code", "problem details", "validation", "security"],
        evaluation_criteria=["correctness", "depth", "security awareness"],
        expected_answer_characteristics=["uses appropriate status codes", "returns structured errors", "avoids leaking internals", "mentions problem details"],
    ))
    examples.append(_qg(
        example_id=nid("rest"), category="rest_apis", difficulty="advanced",
        question="How do you design an idempotent, retry-safe API for state-changing operations?",
        topic="rest-idempotency",
        expected_concepts=["idempotency", "safe methods", "retry", "keys", "concurrency"],
        evaluation_criteria=["correctness", "depth", "design quality"],
        expected_answer_characteristics=["explains safe/idempotent methods", "describes idempotency keys", "covers concurrent duplicate handling"],
    ))

    # Additional database concepts
    examples.append(_qg(
        example_id=nid("db"), category="database_concepts", difficulty="beginner",
        question="What is the difference between a primary key and a unique constraint?",
        topic="db-key-vs-unique",
        expected_concepts=["primary key", "unique", "not null", "identifies rows"],
        evaluation_criteria=["correctness", "clarity", "precision"],
        expected_answer_characteristics=["notes primary key is unique and not null", "explains unique allows multiple constraints/possibly null", "distinguishes purposes"],
    ))
    examples.append(_qg(
        example_id=nid("db"), category="database_concepts", difficulty="intermediate",
        question="What is an ACID transaction and why does it matter?",
        topic="db-acid",
        expected_concepts=["ACID", "atomicity", "consistency", "isolation", "durability"],
        evaluation_criteria=["correctness", "depth", "accuracy"],
        expected_answer_characteristics=["defines each ACID property", "explains guarantees for multi-step writes", "notes durability/persistence"],
    ))
    examples.append(_qg(
        example_id=nid("db"), category="database_concepts", difficulty="advanced",
        question="How does database connection pooling work and what are common misconfigurations?",
        topic="db-connection-pooling",
        expected_concepts=["connection pool", "connections", "pool size", "timeouts", "leaks"],
        evaluation_criteria=["correctness", "depth", "practical pitfalls"],
        expected_answer_characteristics=["explains pooling/reuse", "covers pool sizing and checkout timeouts", "notes leaks and misconfiguration impacts"],
    ))

    # Additional machine learning
    examples.append(_qg(
        example_id=nid("ml"), category="machine_learning", difficulty="beginner",
        question="What is the difference between training, validation, and test data?",
        topic="ml-data-splits",
        expected_concepts=["training", "validation", "test", "generalization", "overfitting"],
        evaluation_criteria=["correctness", "clarity", "purpose"],
        expected_answer_characteristics=["explains each split's role", "notes validation for tuning and test for final evaluation", "prevents leakage"],
    ))
    examples.append(_qg(
        example_id=nid("ml"), category="machine_learning", difficulty="intermediate",
        question="What is bias-variance trade-off in model selection?",
        topic="ml-bias-variance",
        expected_concepts=["bias", "variance", "model complexity", "generalization", "trade-off"],
        evaluation_criteria=["correctness", "depth", "practical implications"],
        expected_answer_characteristics=["defines bias and variance", "explains the trade-off with complexity", "links to overfitting/underfitting"],
    ))
    examples.append(_qg(
        example_id=nid("ml"), category="machine_learning", difficulty="advanced",
        question="How would you handle class imbalance in a classification pipeline?",
        topic="ml-class-imbalance",
        expected_concepts=["class imbalance", "resampling", "class weights", "metrics", "threshold"],
        evaluation_criteria=["correctness", "depth", "applied judgment"],
        expected_answer_characteristics=["describes resampling/weights", "recommends appropriate metrics", "notes threshold and evaluation care"],
    ))

    # Additional generative AI
    examples.append(_qg(
        example_id=nid("genai"), category="generative_ai", difficulty="beginner",
        question="What is prompt engineering and what is a basic example of writing a clearer prompt?",
        topic="genai-prompt-engineering",
        expected_concepts=["prompt engineering", "instructions", "context", "format", "clarity"],
        evaluation_criteria=["correctness", "clarity", "practicality"],
        expected_answer_characteristics=["explains prompt design", "gives a before/after example", "notes specificity and format"],
    ))
    examples.append(_qg(
        example_id=nid("genai"), category="generative_ai", difficulty="intermediate",
        question="What is an embedding and how is it used in semantic search?",
        topic="genai-embeddings",
        expected_concepts=["embedding", "vector", "semantic similarity", "semantic search", "distance"],
        evaluation_criteria=["correctness", "depth", "application"],
        expected_answer_characteristics=["explains embeddings as vectors", "describes similarity search", "notes semantic vs lexical"],
    ))
    examples.append(_qg(
        example_id=nid("genai"), category="generative_ai", difficulty="advanced",
        question="Explain the role of attention in a transformer and why it enables context-aware generation.",
        topic="genai-attention",
        expected_concepts=["attention", "transformer", "context", "weights", "relationships"],
        evaluation_criteria=["correctness", "depth", "accuracy"],
        expected_answer_characteristics=["explains attention weighting", "describes context aggregation", "notes scalability/limitations"],
    ))

    # Additional RAG
    examples.append(_qg(
        example_id=nid("rag"), category="rag", difficulty="beginner",
        question="What is chunking in a RAG pipeline and why does chunk size matter?",
        topic="rag-chunking",
        expected_concepts=["chunking", "chunk size", "context", "retrieval", "boundaries"],
        evaluation_criteria=["correctness", "depth", "trade-offs"],
        expected_answer_characteristics=["explains chunking text into passages", "notes trade-offs of size", "mentions overlap/boundaries"],
    ))
    examples.append(_qg(
        example_id=nid("rag"), category="rag", difficulty="intermediate",
        question="What is the difference between retrieval and re-ranking in a RAG pipeline?",
        topic="rag-retrieval-reranking",
        expected_concepts=["retrieval", "candidate generation", "re-ranking", "relevance", "precision"],
        evaluation_criteria=["correctness", "depth", "pipeline design"],
        expected_answer_characteristics=["distinguishes retrieval vs re-ranking", "explains candidate sets and ordering", "notes accuracy/latency trade-offs"],
    ))
    examples.append(_qg(
        example_id=nid("rag"), category="rag", difficulty="advanced",
        question="How do you handle missing or insufficient retrieved context in a RAG answer?",
        topic="rag-abstention",
        expected_concepts=["abstention", "insufficient context", "grounding", "fallback", "calibration"],
        evaluation_criteria=["correctness", "depth", "design judgment"],
        expected_answer_characteristics=["describes abstention when context is insufficient", "explains grounding/fallback", "notes avoiding unsupported answers"],
    ))

    # Additional LLM fundamentals
    examples.append(_qg(
        example_id=nid("llm"), category="llm_fundamentals", difficulty="beginner",
        question="What does it mean for a language model to be autoregressive?",
        topic="llm-autoregressive",
        expected_concepts=["autoregressive", "next token", "sequential generation", "conditional"],
        evaluation_criteria=["correctness", "clarity"],
        expected_answer_characteristics=["explains sequential next-token generation", "notes conditional on prior tokens", "links to sampling"],
    ))
    examples.append(_qg(
        example_id=nid("llm"), category="llm_fundamentals", difficulty="intermediate",
        question="What are hallucinations and why do they occur in language models?",
        topic="llm-hallucination-basics",
        expected_concepts=["hallucination", "generation", "fluency", "factuality", "causes"],
        evaluation_criteria=["correctness", "depth", "accuracy"],
        expected_answer_characteristics=["defines hallucination", "explains causes (probabilistic generation, gaps)", "notes mitigation basics"],
    ))
    examples.append(_qg(
        example_id=nid("llm"), category="llm_fundamentals", difficulty="advanced",
        question="How do evaluation metrics for LLM outputs differ from traditional software correctness checks?",
        topic="llm-evaluation-fundamentals",
        expected_concepts=["evaluation", "metrics", "ground truth", "judgment", "non-determinism"],
        evaluation_criteria=["correctness", "depth", "evaluation design"],
        expected_answer_characteristics=["contrasts fuzzy/nuanced LLM outputs vs deterministic checks", "notes metrics/judges and datasets", "addresses non-determinism and validation"],
    ))

    # More Python
    examples.append(_qg(
        example_id=nid("python"), category="python", difficulty="intermediate",
        question="What is the difference between a generator and a regular function in Python?",
        topic="python-generators",
        expected_concepts=["generator", "yield", "lazy evaluation", "iterators", "memory"],
        evaluation_criteria=["correctness", "clarity", "trade-offs"],
        expected_answer_characteristics=["explains yield/lazy iteration", "notes memory benefits", "describes when to use generators"],
    ))
    examples.append(_qg(
        example_id=nid("python"), category="python", difficulty="advanced",
        question="How does the Python GIL affect multiprocessing versus threading for CPU-bound work?",
        topic="python-gil-multiprocessing",
        expected_concepts=["GIL", "threading", "multiprocessing", "CPU-bound", "parallelism"],
        evaluation_criteria=["correctness", "depth", "accuracy"],
        expected_answer_characteristics=["contrasts threads and processes", "explains parallel execution", "notes IPC/memory trade-offs"],
    ))

    # More JavaScript
    examples.append(_qg(
        example_id=nid("javascript"), category="javascript", difficulty="intermediate",
        question="What is the purpose of async/await and how does it relate to promises?",
        topic="javascript-async-await",
        expected_concepts=["async/await", "promises", "asynchronous", "error handling"],
        evaluation_criteria=["correctness", "clarity", "accuracy"],
        expected_answer_characteristics=["explains async/await syntax over promises", "describes try/catch error handling", "notes it is not multithreading"],
    ))
    examples.append(_qg(
        example_id=nid("javascript"), category="javascript", difficulty="advanced",
        question="How does JavaScript's memory management work and what can cause memory leaks?",
        topic="javascript-memory",
        expected_concepts=["garbage collection", "reachability", "memory leaks", "closures", "listeners"],
        evaluation_criteria=["correctness", "depth", "practical causes"],
        expected_answer_characteristics=["explains GC and reachability", "lists leak causes", "mitigation strategies"],
    ))

    # More SQL
    examples.append(_qg(
        example_id=nid("sql"), category="sql", difficulty="beginner",
        question="What is the purpose of the SQL ORDER BY and LIMIT clauses?",
        topic="sql-order-limit",
        expected_concepts=["ORDER BY", "LIMIT", "sorting", "top N"],
        evaluation_criteria=["correctness", "clarity"],
        expected_answer_characteristics=["explains sorting", "limits rows", "notes determinism with ties"],
    ))
    examples.append(_qg(
        example_id=nid("sql"), category="sql", difficulty="intermediate",
        question="What is SQL injection and how can parameterized queries prevent it?",
        topic="sql-injection",
        expected_concepts=["SQL injection", "parameterized queries", "input handling", "security"],
        evaluation_criteria=["correctness", "depth", "security accuracy"],
        expected_answer_characteristics=["explains injection", "describes parameterized queries", "notes not string concatenation"],
    ))

    # More DSA
    examples.append(_qg(
        example_id=nid("dsa"), category="data_structures_algorithms", difficulty="beginner",
        question="What is a stack and how does it differ from a queue?",
        topic="dsa-stack-queue",
        expected_concepts=["stack", "queue", "LIFO", "FIFO", "operations"],
        evaluation_criteria=["correctness", "clarity", "examples"],
        expected_answer_characteristics=["defines LIFO vs FIFO", "lists operations", "gives use cases"],
    ))
    examples.append(_qg(
        example_id=nid("dsa"), category="data_structures_algorithms", difficulty="intermediate",
        question="How does merge sort work and what is its time and space complexity?",
        topic="dsa-merge-sort",
        expected_concepts=["merge sort", "divide and conquer", "merging", "O(n log n)", "O(n) space"],
        evaluation_criteria=["correctness", "depth", "complexity analysis"],
        expected_answer_characteristics=["explains divide/merge", "gives O(n log n) time", "notes O(n) auxiliary space and stability"],
    ))

    # More backend
    examples.append(_qg(
        example_id=nid("backend"), category="backend", difficulty="beginner",
        question="What is middleware in a web application framework and what does it do?",
        topic="backend-middleware",
        expected_concepts=["middleware", "request/response", "pipeline", "cross-cutting concerns"],
        evaluation_criteria=["correctness", "clarity", "examples"],
        expected_answer_characteristics=["explains middleware in the request pipeline", "gives examples (logging, auth)", "notes ordering"],
    ))
    examples.append(_qg(
        example_id=nid("backend"), category="backend", difficulty="intermediate",
        question="How does caching improve backend performance and what are the key invalidation concerns?",
        topic="backend-caching",
        expected_concepts=["caching", "cache hit/miss", "invalidation", "staleness", "consistency"],
        evaluation_criteria=["correctness", "depth", "trade-offs"],
        expected_answer_characteristics=["explains caching benefits", "covers invalidation strategies", "notes staleness/consistency trade-offs"],
    ))

    # More REST APIs
    examples.append(_qg(
        example_id=nid("rest"), category="rest_apis", difficulty="beginner",
        question="What is the difference between a GET and a POST request in REST?",
        topic="rest-get-post",
        expected_concepts=["GET", "POST", "safe", "idempotent", "data creation"],
        evaluation_criteria=["correctness", "clarity", "accuracy"],
        expected_answer_characteristics=["explains retrieval vs creation", "notes safety/idempotency semantics", "covers side effects"],
    ))
    examples.append(_qg(
        example_id=nid("rest"), category="rest_apis", difficulty="intermediate",
        question="What is HATEOAS and how does it relate to RESTful API design?",
        topic="rest-hateoas",
        expected_concepts=["HATEOAS", "hypermedia", "links", "discoverability", "REST"],
        evaluation_criteria=["correctness", "depth", "accuracy"],
        expected_answer_characteristics=["explains hypermedia linking", "describes runtime discoverability", "notes REST maturity/debate"],
    ))

    # More database concepts
    examples.append(_qg(
        example_id=nid("db"), category="database_concepts", difficulty="beginner",
        question="What is a database schema and why is it important?",
        topic="db-schema",
        expected_concepts=["schema", "structure", "tables", "constraints", "contract"],
        evaluation_criteria=["correctness", "clarity", "importance"],
        expected_answer_characteristics=["defines schema as structure/contract", "lists components", "notes consistency/migrations"],
    ))
    examples.append(_qg(
        example_id=nid("db"), category="database_concepts", difficulty="intermediate",
        question="What is a database transaction and how does rollback work?",
        topic="db-transaction-rollback",
        expected_concepts=["transaction", "commit", "rollback", "atomicity", "errors"],
        evaluation_criteria=["correctness", "clarity", "accuracy"],
        expected_answer_characteristics=["defines transaction", "explains commit/rollback", "notes atomicity on failure"],
    ))

    # More machine learning
    examples.append(_qg(
        example_id=nid("ml"), category="machine_learning", difficulty="beginner",
        question="What is a feature and a label in machine learning?",
        topic="ml-features-labels",
        expected_concepts=["feature", "label", "input", "target", "training"],
        evaluation_criteria=["correctness", "clarity"],
        expected_answer_characteristics=["defines features as inputs and label as target", "gives an example", "notes training usage"],
    ))
    examples.append(_qg(
        example_id=nid("ml"), category="machine_learning", difficulty="intermediate",
        question="What is cross-validation and why is it used?",
        topic="ml-cross-validation",
        expected_concepts=["cross-validation", "folds", "model selection", "generalization", "bias"],
        evaluation_criteria=["correctness", "depth", "practicality"],
        expected_answer_characteristics=["explains k-fold splitting", "notes model selection/evaluation", "covers cost/benefits"],
    ))

    # More generative AI
    examples.append(_qg(
        example_id=nid("genai"), category="generative_ai", difficulty="beginner",
        question="What is a language model hallucination and why is it a concern?",
        topic="genai-hallucination-basics",
        expected_concepts=["hallucination", "generation", "factuality", "confidence"],
        evaluation_criteria=["correctness", "clarity", "concern"],
        expected_answer_characteristics=["defines hallucination", "explains why it occurs", "notes why it matters"],
    ))
    examples.append(_qg(
        example_id=nid("genai"), category="generative_ai", difficulty="intermediate",
        question="What is retrieval-augmented generation and how does grounding help factuality?",
        topic="genai-rag-grounding",
        expected_concepts=["RAG", "retrieval", "grounding", "factuality", "context"],
        evaluation_criteria=["correctness", "depth", "application"],
        expected_answer_characteristics=["explains RAG grounding", "links to factuality", "notes limits"],
    ))

    # More RAG
    examples.append(_qg(
        example_id=nid("rag"), category="rag", difficulty="beginner",
        question="What is an embedding in the context of RAG retrieval?",
        topic="rag-embedding",
        expected_concepts=["embedding", "vector", "similarity", "retrieval", "semantic"],
        evaluation_criteria=["correctness", "clarity", "application"],
        expected_answer_characteristics=["explains embeddings as vectors", "describes similarity search", "notes semantic matching"],
    ))
    examples.append(_qg(
        example_id=nid("rag"), category="rag", difficulty="intermediate",
        question="What is chunk overlap in RAG chunking and when is it useful?",
        topic="rag-chunk-overlap",
        expected_concepts=["chunk overlap", "context continuity", "retrieval", "boundaries"],
        evaluation_criteria=["correctness", "depth", "trade-offs"],
        expected_answer_characteristics=["explains overlap between chunks", "notes continuity benefit", "covers cost/token trade-offs"],
    ))

    # More LLM fundamentals
    examples.append(_qg(
        example_id=nid("llm"), category="llm_fundamentals", difficulty="beginner",
        question="What is an AI token and why do providers bill by token?",
        topic="llm-token-billing",
        expected_concepts=["token", "tokenization", "billing", "cost", "model input"],
        evaluation_criteria=["correctness", "clarity", "practicality"],
        expected_answer_characteristics=["explains tokens as units", "describes tokenization", "links billing/cost"],
    ))
    examples.append(_qg(
        example_id=nid("llm"), category="llm_fundamentals", difficulty="intermediate",
        question="What is the difference between a language model and a retrieval system?",
        topic="llm-vs-retrieval",
        expected_concepts=["language model", "retrieval", "generation", "knowledge", "grounding"],
        evaluation_criteria=["correctness", "depth", "contrast"],
        expected_answer_characteristics=["contrasts generation vs retrieval", "notes complementary use (RAG)", "explains knowledge sources"],
    ))

    # Answer-evaluation examples (deterministic consistency uses reference_quality + band)
    examples.append(_ae(
        example_id=nid("ae"), category="python", difficulty="beginner",
        question="What is a list comprehension in Python?",
        topic="python-list-comprehension",
        candidate_answer="A list comprehension is a concise way to build a list from an expression, like [x*2 for x in nums] which doubles each number.",
        reference_quality="correct",
        expected_overall_band="high",
        expected_concepts=["list comprehension", "concise", "expression", "iteration"],
        evaluation_criteria=["correctness", "clarity", "completeness"],
    ))
    examples.append(_ae(
        example_id=nid("ae"), category="sql", difficulty="intermediate",
        question="What does the SQL GROUP BY clause do?",
        topic="sql-group-by",
        candidate_answer="GROUP BY groups rows that share the same values so aggregate functions like COUNT and SUM can be computed per group.",
        reference_quality="correct",
        expected_overall_band="high",
        expected_concepts=["GROUP BY", "aggregate", "groups"],
        evaluation_criteria=["correctness", "clarity", "completeness"],
    ))
    examples.append(_ae(
        example_id=nid("ae"), category="javascript", difficulty="intermediate",
        question="What is a Promise in JavaScript?",
        topic="javascript-promise",
        candidate_answer="A promise is an object representing the eventual completion or failure of an asynchronous operation, with then and catch to handle results and errors.",
        reference_quality="correct",
        expected_overall_band="high",
        expected_concepts=["Promise", "asynchronous", "eventual completion", "then/catch"],
        evaluation_criteria=["correctness", "clarity", "completeness"],
    ))
    examples.append(_ae(
        example_id=nid("ae"), category="python", difficulty="advanced",
        question="What is the difference between shallow and deep copying in Python?",
        topic="python-copying",
        candidate_answer="shallow copy copies the outer container but nested objects are shared, while deep copy recursively copies nested objects so changes are independent.",
        reference_quality="correct",
        expected_overall_band="high",
        expected_concepts=["shallow copy", "deep copy", "shared references", "copy module"],
        evaluation_criteria=["correctness", "depth", "clarity"],
    ))
    examples.append(_ae(
        example_id=nid("ae"), category="machine_learning", difficulty="intermediate",
        question="What is overfitting in machine learning?",
        topic="ml-overfitting-short",
        candidate_answer="The model memorized the training data including noise and performs poorly on new data.",
        reference_quality="correct",
        expected_overall_band="high",
        expected_concepts=["overfitting", "training data", "generalization", "noise"],
        evaluation_criteria=["correctness", "clarity", "fairness to concise answers"],
    ))
    examples.append(_ae(
        example_id=nid("ae"), category="sql", difficulty="advanced",
        question="What is a deadlock in database transactions?",
        topic="sql-deadlock",
        candidate_answer="Two transactions each hold a lock the other needs, so both wait forever. The database detects it and aborts one.",
        reference_quality="correct",
        expected_overall_band="high",
        expected_concepts=["deadlock", "locks", "circular wait", "detection", "abort"],
        evaluation_criteria=["correctness", "depth", "completeness"],
    ))
    examples.append(_ae(
        example_id=nid("ae"), category="python", difficulty="intermediate",
        question="What is a Python decorator?",
        topic="python-decorator-wrong",
        candidate_answer="A decorator is a keyword that speeds up a function by compiling it to machine code, like a JIT compiler.",
        reference_quality="incorrect",
        expected_overall_band="low",
        expected_concepts=["decorator", "function", "higher-order", "wrapper"],
        evaluation_criteria=["correctness", "clarity", "identifying incorrect statements"],
    ))
    examples.append(_ae(
        example_id=nid("ae"), category="javascript", difficulty="beginner",
        question="What is the difference between == and === in JavaScript?",
        topic="javascript-equality-partial",
        candidate_answer="== and === both compare values in JavaScript, and === is the stricter version of the equality check.",
        reference_quality="partial",
        expected_overall_band="medium",
        expected_concepts=["==", "===", "type coercion", "strict equality"],
        evaluation_criteria=["correctness", "clarity", "completeness"],
    ))
    examples.append(_ae(
        example_id=nid("ae"), category="generative_ai", difficulty="intermediate",
        question="What is temperature in language model sampling?",
        topic="genai-temperature-partial",
        candidate_answer="Temperature scales the logit distribution; higher values make sampling more random and creative, lower values make it more deterministic.",
        reference_quality="correct",
        expected_overall_band="high",
        expected_concepts=["temperature", "logits", "sampling", "randomness", "determinism"],
        evaluation_criteria=["correctness", "depth", "clarity"],
    ))
    examples.append(_ae(
        example_id=nid("ae"), category="database_concepts", difficulty="beginner",
        question="What does a primary key guarantee?",
        topic="db-primary-key-verbose",
        candidate_answer="A primary key is a huge complex structure with many settings and options that database administrators use in many different scenarios for various reasons across many systems, and it is very important for data. It relates to tables and rows and how data is stored and organized, and there are many different ways to think about it depending on the database system being used and the particular requirements of the application, the workload, the expected growth, the access patterns, the existing data, the team's preferences, the organization's standards, the tooling that is available, the version of the database software, the operating system, the network configuration, the security model, the compliance requirements, the backup strategy, the replication setup, the monitoring and alerting, the incident history, the documentation, the training, the onboarding, the review process, the approval workflow, the change management, the testing, the staging environment, the production environment, and the long-term maintenance plan. It is a broad topic with many perspectives and it is very important overall for the correctness and the performance and the maintainability of a typical data-driven application.",
        reference_quality="incorrect",
        expected_overall_band="low",
        expected_concepts=["primary key", "unique", "not null", "identifies rows"],
        evaluation_criteria=["correctness", "clarity", "avoiding reward for irrelevant verbosity"],
    ))

    # RAG examples (deterministic retrieval metrics use source_text + relevant_snippet)
    examples.append(_rag(
        example_id=nid("ragdoc"), category="rag", difficulty="beginner",
        query="What is retrieval-augmented generation?",
        source_title="RAG Overview",
        source_text="Retrieval-augmented generation (RAG) combines document retrieval with text generation. A retriever finds relevant passages and a language model conditions its answer on those passages to improve grounding and use of fresh knowledge.",
        relevant_snippet="Retrieval-augmented generation (RAG) combines document retrieval with text generation.",
        expected_concepts=["RAG", "retrieval", "generation", "grounding"],
        evaluation_criteria=["correctness", "relevance", "grounding"],
    ))
    examples.append(_rag(
        example_id=nid("ragdoc"), category="rag", difficulty="intermediate",
        query="How does dense vector retrieval differ from keyword search?",
        source_title="Retrieval Methods",
        source_text="Dense retrieval maps text to embedding vectors and finds semantically similar passages, which handles paraphrases. Keyword search such as BM25 matches exact terms and excels when users query specific names or identifiers.",
        relevant_snippet="Dense retrieval maps text to embedding vectors and finds semantically similar passages",
        expected_concepts=["dense retrieval", "embeddings", "semantic", "BM25", "keyword", "exact terms"],
        evaluation_criteria=["correctness", "depth", "trade-offs"],
    ))
    examples.append(_rag(
        example_id=nid("ragdoc"), category="llm_fundamentals", difficulty="advanced",
        query="How can you reduce hallucinations in a generative pipeline?",
        source_title="Factuality and Grounding",
        source_text="Grounding model outputs in retrieved context and requiring citations reduces hallucination. Verifying claims against sources and using constrained or structured outputs further improve factuality, though no method eliminates hallucination entirely.",
        relevant_snippet="Grounding model outputs in retrieved context and requiring citations reduces hallucination.",
        expected_concepts=["hallucination", "grounding", "retrieval", "citations", "verification"],
        evaluation_criteria=["correctness", "depth", "practical mitigation"],
    ))
    examples.append(_rag(
        example_id=nid("ragdoc"), category="rag", difficulty="advanced",
        query="How do you evaluate retrieval precision and recall?",
        source_title="RAG Evaluation",
        source_text="Retrieval precision measures the fraction of retrieved chunks that are relevant, while recall measures the fraction of all relevant chunks retrieved. Mean reciprocal rank captures how high the top relevant result appears. Evaluation requires a labeled set of queries with known relevant chunks.",
        relevant_snippet="Retrieval precision measures the fraction of retrieved chunks that are relevant",
        expected_concepts=["precision", "recall", "relevant chunks", "labeled set", "reciprocal rank"],
        evaluation_criteria=["correctness", "depth", "evaluation design"],
    ))

    return examples


def main() -> None:
    examples = build_examples()
    # Stable ordering by id for reproducible diffs.
    examples.sort(key=lambda item: item["id"])
    dataset = {
        "dataset_version": DATASET_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "expert_validated": False,
        "disclaimer": (
            "Representative, technically grounded items for regression measurement. "
            "Not expert-validated. Contains no candidate personal information."
        ),
        "counts": {
            "total": len(examples),
            "by_type": {
                t: sum(1 for e in examples if e["type"] == t)
                for t in sorted({e["type"] for e in examples})
            },
            "by_category": {
                c: sum(1 for e in examples if e["category"] == c)
                for c in sorted({e["category"] for e in examples})
            },
            "by_difficulty": {
                d: sum(1 for e in examples if e["difficulty"] == d)
                for d in DIFFICULTIES
            },
        },
        "examples": examples,
    }
    OUTPUT_PATH.write_text(json.dumps(dataset, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(examples)} examples to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
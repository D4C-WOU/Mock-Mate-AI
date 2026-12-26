from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable, Iterable

# Default token proxy: word runs plus standalone punctuation. This is an
# approximation of subword tokens; it is deterministic and configurable via the
# injected tokenizer when a real tokenizer is available.
_TOKEN_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)

# Sentence / clause terminators that indicate a preferred chunk boundary.
_SENTENCE_END = frozenset({".", "!", "?", ";", ":"})

# Minimum fraction of max_tokens a chunk should retain when snapping a boundary.
_MIN_SNAP_FRACTION = 0.6

BoundarySpan = tuple[int, int]  # (start_char, end_char)


@dataclass(frozen=True, slots=True)
class Chunk:
    """A single chunk of text with character offsets and provenance metadata."""

    content: str
    start_char: int
    end_char: int
    token_count: int
    metadata: dict[str, Any]


def tokenize(text: str) -> list[BoundarySpan]:
    """Split text into tokens with character offsets.

    Whitespace is treated as a separator, not a token. Each token records its
    character span so chunk boundaries can preserve precise offsets.
    """
    tokens: list[BoundarySpan] = []
    for match in _TOKEN_RE.finditer(text):
        tokens.append((match.start(), match.end()))
    return tokens


def default_token_counter(text: str) -> int:
    """Count tokens using the default proxy tokenizer."""
    return len(_TOKEN_RE.findall(text))


def _is_break_before(
    text: str,
    tokens: list[BoundarySpan],
    index: int,
) -> bool:
    """Return True if a paragraph or sentence boundary exists right before ``index``."""
    if index <= 0 or index >= len(tokens):
        return False
    gap = text[tokens[index - 1][1] : tokens[index][0]]
    if "\n\n" in gap or "\r\n\r\n" in gap:
        return True
    stripped = gap.strip()
    if stripped and stripped[-1] in _SENTENCE_END:
        return True
    return False


def _snap_boundary(
    text: str,
    tokens: list[BoundarySpan],
    start: int,
    end: int,
    max_tokens: int,
) -> int:
    """Snap the chunk end back to the nearest sentence/paragraph boundary.

    The snapped boundary must still leave at least ``max_tokens * 0.6`` tokens
    for the chunk; otherwise the hard ``end`` is kept to avoid tiny fragments.
    """
    if end >= len(tokens):
        return len(tokens)
    min_end = start + max(1, int(max_tokens * _MIN_SNAP_FRACTION))
    candidate = end
    for index in range(end - 1, min_end - 1, -1):
        if _is_break_before(text, tokens, index):
            candidate = index
            break
    return max(start + 1, candidate)


def chunk_text(
    text: str,
    *,
    max_tokens: int = 800,
    overlap_tokens: int = 120,
    tokenizer: Callable[[str], list[BoundarySpan]] = tokenize,
    base_metadata: dict[str, Any] | None = None,
) -> list[Chunk]:
    """Split ``text`` into bounded chunks with paragraph/sentence-preferred boundaries.

    Chunks are approximately ``max_tokens`` long with ``overlap_tokens`` of
    overlap from the previous chunk. Character offsets are preserved exactly.
    ``base_metadata`` is merged into every chunk's metadata (the ingestion layer
    adds document-specific fields such as document_id and chunk_index).
    """
    if max_tokens <= 0:
        raise ValueError("max_tokens must be positive.")
    if overlap_tokens < 0:
        raise ValueError("overlap_tokens must be non-negative.")

    effective_overlap = min(overlap_tokens, max_tokens // 2)
    tokens = tokenizer(text)
    if not tokens or not text.strip():
        return []

    merged_metadata = dict(base_metadata or {})
    chunks: list[Chunk] = []
    chunk_start = 0

    while chunk_start < len(tokens):
        hard_end = min(chunk_start + max_tokens, len(tokens))
        chunk_end = _snap_boundary(text, tokens, chunk_start, hard_end, max_tokens)
        if chunk_end <= chunk_start:
            chunk_end = min(chunk_start + max_tokens, len(tokens))

        start_char = tokens[chunk_start][0]
        end_char = tokens[chunk_end - 1][1]
        content = text[start_char:end_char]
        chunk_tokens = chunk_end - chunk_start

        metadata = dict(merged_metadata)
        metadata["token_count"] = chunk_tokens
        metadata["start_char"] = start_char
        metadata["end_char"] = end_char
        chunks.append(
            Chunk(
                content=content,
                start_char=start_char,
                end_char=end_char,
                token_count=chunk_tokens,
                metadata=metadata,
            )
        )

        if chunk_end >= len(tokens):
            break

        next_start = chunk_end - effective_overlap
        if next_start <= chunk_start:
            next_start = chunk_end
        chunk_start = next_start

    # Recompute chunk_index-free metadata ordering: indices are assigned by the
    # caller because they depend on the stored sequence.
    return chunks


def chunks_to_markdown(
    chunks: Iterable[Chunk],
    *,
    max_chars: int = 1200,
) -> str:
    """Render chunks as a compact markdown block for prompt injection."""
    parts: list[str] = []
    for index, chunk in enumerate(chunks):
        content = chunk.content.strip()
        if not content:
            continue
        if len(content) > max_chars:
            content = content[:max_chars] + "..."
        parts.append(f"### Chunk {index + 1}\n{content}")
    return "\n\n".join(parts)

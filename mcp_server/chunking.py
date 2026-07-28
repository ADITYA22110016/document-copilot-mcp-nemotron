"""Recursive character-based chunking with overlap.

Splits on the largest available separator first (paragraphs, then lines, then
sentences, then words) so chunks stay semantically coherent instead of cutting
mid-sentence whenever a bigger boundary is available.
"""
from dataclasses import dataclass

_SEPARATORS = ["\n\n", "\n", ". ", " "]


@dataclass(frozen=True)
class Chunk:
    text: str
    index: int


def _split_on_separator(text: str, separators: list[str]) -> list[str]:
    if not separators:
        return list(text)
    sep, rest = separators[0], separators[1:]
    if sep not in text:
        return _split_on_separator(text, rest)
    return [piece for piece in text.split(sep) if piece]


def chunk_text(text: str, chunk_size: int = 800, chunk_overlap: int = 120) -> list[Chunk]:
    """Greedily pack separator-delimited pieces into ~chunk_size windows with overlap."""
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    text = text.strip()
    if not text:
        return []

    pieces = _split_on_separator(text, _SEPARATORS)

    chunks: list[str] = []
    current = ""
    for piece in pieces:
        candidate = f"{current} {piece}".strip() if current else piece
        if len(candidate) <= chunk_size:
            current = candidate
            continue

        if current:
            chunks.append(current)
        if len(piece) <= chunk_size:
            current = piece
        else:
            # A single piece is still too big (e.g. no spaces) — hard-split it.
            for start in range(0, len(piece), chunk_size - chunk_overlap):
                chunks.append(piece[start:start + chunk_size])
            current = ""

    if current:
        chunks.append(current)

    overlapped = _apply_overlap(chunks, chunk_overlap)
    return [Chunk(text=c, index=i) for i, c in enumerate(overlapped)]


def _apply_overlap(chunks: list[str], overlap: int) -> list[str]:
    if overlap <= 0 or len(chunks) <= 1:
        return chunks
    result = [chunks[0]]
    for prev, curr in zip(chunks, chunks[1:]):
        tail = prev[-overlap:]
        result.append(f"{tail} {curr}".strip())
    return result

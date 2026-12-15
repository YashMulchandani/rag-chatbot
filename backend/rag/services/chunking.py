"""Split text into overlapping chunks that respect paragraph and sentence boundaries.

Splitting on natural boundaries (instead of every N characters) keeps each
chunk readable on its own, which improves both retrieval and citations.
"""
import re

_SEPARATORS = ["\n\n", "\n", r"(?<=[.!?])\s+", " "]
_HEADING = re.compile(r"^#{1,6}\s")


def chunk_text(text: str, chunk_size: int = 900, overlap: int = 150) -> list[str]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if not 0 <= overlap < chunk_size:
        raise ValueError("overlap must be >= 0 and smaller than chunk_size")

    text = text.strip()
    if not text:
        return []

    pieces = _split(text, chunk_size, 0)
    return _merge(pieces, chunk_size, overlap)


def _split(text: str, size: int, level: int) -> list[str]:
    """Recursively split until every piece fits in `size` characters."""
    if len(text) <= size:
        return [text]
    if level >= len(_SEPARATORS):
        return [text[i : i + size] for i in range(0, len(text), size)]

    sep = _SEPARATORS[level]
    parts = re.split(sep, text) if sep.startswith("(") else text.split(sep)
    out: list[str] = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        out.extend(_split(part, size, level + 1) if len(part) > size else [part])
    return out


def _merge(pieces: list[str], size: int, overlap: int) -> list[str]:
    """Greedily pack small pieces into chunks, carrying a tail of each chunk into the next."""
    chunks: list[str] = []
    current = ""
    for piece in pieces:
        # A Markdown heading starts a new section: keep sections in separate chunks.
        if current and _HEADING.match(piece):
            chunks.append(current)
            current = piece
            continue
        candidate = f"{current}\n{piece}" if current else piece
        if len(candidate) <= size:
            current = candidate
            continue
        if current:
            chunks.append(current)
            tail = _tail(current, overlap)
            current = f"{tail}\n{piece}" if tail and len(tail) + len(piece) + 1 <= size else piece
        else:
            current = piece
    if current:
        chunks.append(current)
    return chunks


def _tail(text: str, overlap: int) -> str:
    if overlap == 0:
        return ""
    tail = text[-overlap:]
    # Start the overlap at a word boundary so chunks don't begin mid-word.
    space = tail.find(" ")
    return tail[space + 1 :] if 0 <= space < len(tail) - 1 else tail

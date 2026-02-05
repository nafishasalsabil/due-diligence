from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional
import re
import uuid


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    doc_id: str
    page: int
    chunk_index: int
    text: str
    bbox: Optional[Dict[str, Any]] = None


def normalize_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def chunk_text(doc_id: str, page: int, text: str, *, max_chars: int = 900, overlap: int = 120) -> List[Chunk]:
    """
    Simple sliding-window chunker by characters (fast + deterministic).
    """
    t = normalize_ws(text)
    if not t:
        return []

    chunks: List[Chunk] = []
    start = 0
    idx = 0

    while start < len(t):
        end = min(len(t), start + max_chars)
        piece = t[start:end].strip()

        if piece:
            chunks.append(
                Chunk(
                    chunk_id=str(uuid.uuid4()),
                    doc_id=doc_id,
                    page=page,
                    chunk_index=idx,
                    text=piece,
                    bbox=None,
                )
            )
            idx += 1

        if end == len(t):
            break

        start = max(0, end - overlap)

    return chunks

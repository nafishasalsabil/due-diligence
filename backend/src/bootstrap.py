from __future__ import annotations

from pathlib import Path
from typing import List, Tuple

from src.storage.memory_store import STORE


def _read_manifest(repo_root: Path) -> List[Tuple[str, str]]:
    """
    Reads data/index_manifest.txt where each line is a repo-relative path to a PDF.
    Returns: [(filename, storage_uri), ...]
    """
    manifest = repo_root / "data" / "index_manifest.txt"
    if not manifest.exists():
        return []

    out: List[Tuple[str, str]] = []
    for raw in manifest.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        storage_uri = line  # repo-relative
        filename = Path(line).name
        out.append((filename, storage_uri))
    return out


def bootstrap_index(repo_root: str | Path) -> dict:
    """
    Called at app startup. Rebuilds in-memory index by indexing all PDFs in manifest.
    Because STORE is memory-only, this is expected to run on every restart.
    """
    root = Path(repo_root).resolve()
    docs = _read_manifest(root)

    indexed = 0
    errors: List[str] = []

    for filename, storage_uri in docs:
        try:
            STORE.index_document_pdf(filename=filename, storage_uri=storage_uri)
            indexed += 1
        except Exception as e:
            errors.append(f"{storage_uri}: {e}")

    return {
        "manifest_docs": len(docs),
        "indexed": indexed,
        "errors": errors,
        "chunks": len(getattr(STORE.index, "_chunk_lookup", [])),
    }

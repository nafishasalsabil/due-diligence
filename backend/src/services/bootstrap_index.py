from __future__ import annotations

import json
import os
from pathlib import Path
from typing import List

from src.storage.memory_store import STORE


def _repo_root() -> Path:
    # backend/src/services/bootstrap_index.py -> parents:
    # services(0) -> src(1) -> backend(2) -> DueDiligence repo root(3)
    return Path(__file__).resolve().parents[3]


def _load_manifest(manifest_abs: Path) -> List[str]:
    if not manifest_abs.exists():
        return []
    data = json.loads(manifest_abs.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not all(isinstance(x, str) for x in data):
        raise RuntimeError(f"Manifest must be a JSON array of strings: {manifest_abs}")
    return data


def bootstrap_index_from_manifest(manifest_rel: str = "data/index_manifest.json") -> dict:
    root = _repo_root()
    manifest_abs = (root / manifest_rel).resolve()

    files = _load_manifest(manifest_abs)

    indexed: List[str] = []
    failed: List[dict] = []

    for uri in files:
        try:
            # allow both "data/x.pdf" and absolute paths
            abs_uri = Path(uri)
            if not abs_uri.is_absolute():
                abs_uri = (root / uri).resolve()

            filename = os.path.basename(str(abs_uri))
            STORE.index_document_pdf(filename=filename, storage_uri=str(abs_uri))
            indexed.append(str(abs_uri))
        except Exception as e:
            failed.append({"uri": uri, "error": str(e)})

    return {
        "repo_root": str(root),
        "manifest": str(manifest_abs),
        "count_manifest": len(files),
        "indexed": len(indexed),
        "failed": failed,
        "docs": len(STORE.index.docs),
        "chunks": len(getattr(STORE.index, "_chunk_lookup", [])),
    }

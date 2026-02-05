from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List
from src.indexing.pdf_parser import extract_pdf_pages
from src.indexing.chunker import chunk_text


def index_pdf_into_store(store: Any, *, filename: str, storage_uri: str, mime_type: str) -> Dict[str, Any]:
    """
    Minimal indexing for demo:
    - supports PDF only
    - extracts text per page
    - chunks and stores into store
    """
    path = Path(storage_uri)
    if not path.exists():
        raise FileNotFoundError(str(path))

    if mime_type != "application/pdf":
        raise ValueError(f"Unsupported mime_type for demo: {mime_type}")

    doc = store.upsert_document(filename=filename, storage_uri=storage_uri, mime_type=mime_type)

    all_chunks: List[dict] = []
    for page_no, text in extract_pdf_pages(path):
        chunks = chunk_text(doc_id=doc.doc_id, page=page_no, text=text)
        for c in chunks:
            all_chunks.append(
                {
                    "chunk_id": c.chunk_id,
                    "doc_id": c.doc_id,
                    "page": c.page,
                    "chunk_index": c.chunk_index,
                    "text": c.text,
                    "bbox": c.bbox,
                }
            )

    store.add_chunks(doc.doc_id, all_chunks)

    return {"doc_id": doc.doc_id, "chunks_indexed": len(all_chunks)}

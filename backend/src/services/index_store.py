from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from src.models.schemas import CitationChunk
from src.utils.pdf_text import extract_pdf_text


@dataclass
class IndexedDoc:
    doc_id: str
    filename: str
    chunks: List[CitationChunk]


class InMemoryIndex:
    def __init__(self) -> None:
        self.docs: Dict[str, IndexedDoc] = {}
        self._vectorizer: TfidfVectorizer | None = None
        self._matrix = None
        self._chunk_lookup: List[CitationChunk] = []

    def _doc_id(self, filename: str) -> str:
        return hashlib.sha1(filename.encode("utf-8")).hexdigest()[:16]

    def index_pdf(self, filename: str, path: str, chunk_size: int = 900) -> str:
        pages = extract_pdf_text(path)
        chunks: List[CitationChunk] = []
        doc_id = self._doc_id(filename)

        for p in pages:
            text = (p.text or "").strip()
            if not text:
                continue

            # simple fixed-size chunks by char length
            start = 0
            while start < len(text):
                end = min(start + chunk_size, len(text))
                snippet = text[start:end]
                chunk_id = f"{doc_id}:p{p.page}:{start}-{end}"
                chunks.append(
                    CitationChunk(
                        chunk_id=chunk_id,
                        doc_id=doc_id,
                        filename=filename,
                        page=p.page,
                        start_char=start,
                        end_char=end,
                        text_snippet=snippet[:240],
                    ).model_dump()
                )
                start = end

        self.docs[doc_id] = IndexedDoc(doc_id=doc_id, filename=filename, chunks=[CitationChunk(**c) for c in chunks])
        self._rebuild()
        return doc_id

    def _rebuild(self) -> None:
        all_chunks: List[CitationChunk] = []
        corpus: List[str] = []
        for d in self.docs.values():
            for c in d.chunks:
                all_chunks.append(c)
                corpus.append(c.text_snippet)

        self._chunk_lookup = all_chunks
        if not corpus:
            self._vectorizer = None
            self._matrix = None
            return

        self._vectorizer = TfidfVectorizer(stop_words="english")
        self._matrix = self._vectorizer.fit_transform(corpus)

    def search(self, query: str, top_k: int = 3) -> List[Tuple[CitationChunk, float]]:
        if not self._vectorizer or self._matrix is None or not self._chunk_lookup:
            return []

        q = self._vectorizer.transform([query])
        scores = (self._matrix @ q.T).toarray().ravel()
        if scores.size == 0:
            return []

        idx = np.argsort(scores)[::-1][:top_k]
        out: List[Tuple[CitationChunk, float]] = []
        for i in idx:
            out.append((self._chunk_lookup[int(i)], float(scores[int(i)])))
        return out

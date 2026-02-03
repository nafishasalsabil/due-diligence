from __future__ import annotations

from dataclasses import dataclass
from typing import List

from pypdf import PdfReader


@dataclass
class PdfPageText:
    page: int
    text: str


def extract_pdf_text(path: str) -> List[PdfPageText]:
    reader = PdfReader(path)
    out: List[PdfPageText] = []
    for i, page in enumerate(reader.pages, start=1):
        txt = page.extract_text() or ""
        out.append(PdfPageText(page=i, text=txt))
    return out

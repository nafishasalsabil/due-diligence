from __future__ import annotations
from pathlib import Path
from typing import List, Tuple
from pypdf import PdfReader


def extract_pdf_pages(path: Path) -> List[Tuple[int, str]]:
    """
    Returns: list of (page_number_1based, page_text)
    """
    reader = PdfReader(str(path))
    out: List[Tuple[int, str]] = []
    for i, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        out.append((i + 1, text))
    return out

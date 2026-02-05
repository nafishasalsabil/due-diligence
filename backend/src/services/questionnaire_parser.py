import re
from typing import List

from src.models.schemas import QuestionModel


def _extract_pdf_text(path: str) -> str:
    """
    Best-effort PDF text extraction.
    Tries pdfplumber first (better layout), falls back to PyPDF2.
    """
    try:
        import pdfplumber  # type: ignore

        chunks: list[str] = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                txt = page.extract_text() or ""
                chunks.append(txt)
        return "\n".join(chunks)

    except Exception:
        pass

    try:
        from PyPDF2 import PdfReader  # type: ignore

        reader = PdfReader(path)
        chunks: list[str] = []
        for p in reader.pages:
            chunks.append(p.extract_text() or "")
        return "\n".join(chunks)

    except Exception as e:
        raise RuntimeError(f"Failed to extract PDF text from {path}: {e}")


def _normalize_lines(text: str) -> list[str]:
    # Normalize hyphenated line breaks and whitespace
    text = text.replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)

    # Split into lines and clean
    lines = []
    for ln in text.split("\n"):
        ln = ln.strip()
        if not ln:
            continue

        # Drop pure page numbers / trivial footer fragments
        if re.fullmatch(r"\d{1,4}", ln):
            continue
        if re.fullmatch(r"Page\s+\d{1,4}(\s+of\s+\d{1,4})?", ln, flags=re.I):
            continue

        lines.append(ln)

    return lines


# Question start patterns:
#  - "1. ...." or "1) ...." or "1 - ...."
#  - "Q1: ...." or "Q1. ...."
_QSTART = re.compile(r"^(?:Q\s*)?(\d{1,4})\s*(?:[.)\-:])\s+(.*\S)$", re.I)


def parse_questionnaire_pdf(path: str, max_questions: int = 300) -> List[QuestionModel]:
    """
    Parse questionnaire questions from a PDF by detecting numbered question starts
    and joining continuation lines into one question text.

    This prevents garbage lines (addresses/headers) being treated as standalone questions.
    """
    raw = _extract_pdf_text(path)
    lines = _normalize_lines(raw)

    questions: list[QuestionModel] = []
    cur_num: int | None = None
    cur_parts: list[str] = []

    def flush():
        nonlocal cur_num, cur_parts
        if cur_num is None:
            cur_parts = []
            return

        text = " ".join(cur_parts).strip()
        text = re.sub(r"\s+", " ", text)

        if text:
            order = len(questions) + 1
            qid = f"Q{order}"
            questions.append(QuestionModel(question_id=qid, order=order, text=text))

        cur_num = None
        cur_parts = []

    for ln in lines:
        m = _QSTART.match(ln)
        if m:
            # New question start
            flush()
            cur_num = int(m.group(1))
            first = m.group(2).strip()

            # Extra noise guard: ignore very short "starts"
            # (helps avoid accidental matches on e.g. "1. 2024")
            if len(first) < 3:
                cur_num = None
                cur_parts = []
                continue

            cur_parts = [first]
        else:
            # Continuation line: attach only if we're inside a question
            if cur_num is not None:
                cur_parts.append(ln)

        if len(questions) >= max_questions:
            break

    flush()
    return questions

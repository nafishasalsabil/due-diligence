from __future__ import annotations

import re
from typing import List

from src.models.schemas import QuestionModel
from src.utils.pdf_text import extract_pdf_text


_QNUM = re.compile(r"^\s*(\d+(\.\d+)*)\s+(.+)$")


def parse_questionnaire_pdf(path: str, max_questions: int = 80) -> List[QuestionModel]:
    pages = extract_pdf_text(path)
    lines: List[str] = []
    for p in pages:
        for ln in (p.text or "").splitlines():
            ln = ln.strip()
            if ln:
                lines.append(ln)

    questions: List[QuestionModel] = []
    order = 1

    for ln in lines:
        # Heuristic 1: actual question marks
        if "?" in ln and len(ln) >= 10:
            questions.append(QuestionModel(question_id=f"Q{order}", order=order, text=ln))
            order += 1
        else:
            # Heuristic 2: numbered prompts (common in questionnaires)
            m = _QNUM.match(ln)
            if m:
                text = m.group(3).strip()
                if len(text) >= 10:
                    questions.append(QuestionModel(question_id=f"Q{order}", order=order, text=text))
                    order += 1

        if len(questions) >= max_questions:
            break

    return questions

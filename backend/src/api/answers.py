from __future__ import annotations

from fastapi import APIRouter, Request

from src.models.enums import AnswerStatus
from src.models.schemas import (
    GenerateSingleAnswerRequest,
    GenerateAllAnswersRequest,
    UpdateAnswerRequest,
)
from src.storage.repo import Repo, AnswerRow
from src.utils.ids import new_id
from src.utils.time import utc_now_iso


router = APIRouter()


def _generate_single_answer_core(*, repo: Repo, index, project_id: str, question_id: str) -> AnswerRow:
    """
    Minimal demo answer generation:
    - Retrieve top chunks from InMemoryIndex using the question text
    - Populate ai_citations + confidence + answerable
    - Persist like the single-answer endpoint does
    """
    project = repo.get_project(project_id)
    if project is None:
        raise ValueError(f"project not found: {project_id}")

    q = next((x for x in project.questions if x.question_id == question_id), None)
    if q is None:
        raise ValueError(f"question not found in project: {question_id}")

    query = (q.question_text or "").strip()
    hits = []
    if index is not None and query:
        # index.search returns List[Tuple[CitationChunk, float]]
        hits = index.search(query, top_k=3) or []

    citations = []
    scores = []
    for chunk, score in hits:
        scores.append(float(score))
        citations.append(
            {
                "chunk_id": getattr(chunk, "chunk_id", None),
                "doc_id": getattr(chunk, "doc_id", None),
                "filename": getattr(chunk, "filename", None),
                "page": getattr(chunk, "page", None),
                "start_char": getattr(chunk, "start_char", None),
                "end_char": getattr(chunk, "end_char", None),
                "text_snippet": getattr(chunk, "text_snippet", None),
                "score": float(score),
            }
        )

    # Simple heuristic for demo
    top_score = max(scores) if scores else 0.0
    answerable = bool(citations) and top_score >= 0.05
    confidence = min(0.95, 0.15 + (top_score * 2.0)) if citations else 0.10

    # Demo answer text (no LLM): stitch snippets
    if citations:
        stitched = " ".join([c["text_snippet"] for c in citations if c.get("text_snippet")])[:1200]
        ai_text = stitched if stitched else "Relevant text found, but empty snippet."
    else:
        ai_text = "Not enough information in the indexed documents."

    now = utc_now_iso()
    existing = repo.get_answer(project_id, question_id)
    version = (existing.version + 1) if existing is not None else 1
    answer_id = existing.answer_id if existing is not None else new_id()
    created_at = existing.created_at if existing is not None else now

    row = AnswerRow(
        answer_id=answer_id,
        project_id=project_id,
        question_id=question_id,
        ai_answer_text=ai_text,
        ai_is_answerable=answerable,
        ai_confidence=float(confidence),
        ai_citations=citations,
        status=AnswerStatus.GENERATED,
        manual_answer_text=getattr(existing, "manual_answer_text", None) if existing else None,
        manual_citations=getattr(existing, "manual_citations", None) if existing else None,
        version=version,
        stale=False,
        created_at=created_at,
        updated_at=now,
    )
    repo.upsert_answer((project_id, question_id), row)
    return row


@router.post("/generate-single-answer")
def generate_single_answer(payload: GenerateSingleAnswerRequest, request: Request):
    repo: Repo = request.app.state.repo
    index = repo.store.index  # <-- change if your app uses a different name
    row = _generate_single_answer_core(repo=repo, index=index, project_id=payload.project_id, question_id=payload.question_id)
    return {"answer": row.__dict__}


@router.post("/generate-all-answers")
def generate_all_answers(payload: GenerateAllAnswersRequest, request: Request):
    repo: Repo = request.app.state.repo
    index = repo.store.index  # <-- change if your app uses a different name
    project = repo.get_project(payload.project_id)
    if project is None:
        raise ValueError(f"project not found: {payload.project_id}")

    questions = sorted(project.questions, key=lambda q: q.order)
    generated = 0

    for q in questions:
        if payload.only_stale:
            existing = repo.get_answer(payload.project_id, q.question_id)
            if existing is not None and getattr(existing, "stale", False) is False:
                continue

        _generate_single_answer_core(repo=repo, index=index, project_id=payload.project_id, question_id=q.question_id)
        generated += 1

    return {"project_id": payload.project_id, "generated_count": generated, "only_stale": payload.only_stale}


@router.post("/update-answer")
def update_answer(payload: UpdateAnswerRequest, request: Request):
    repo: Repo = request.app.state.repo
    existing = repo.get_answer(payload.project_id, payload.question_id)
    now = utc_now_iso()

    if existing is None:
        row = AnswerRow(
            answer_id=new_id(),
            project_id=payload.project_id,
            question_id=payload.question_id,
            ai_answer_text="",
            ai_is_answerable=False,
            ai_confidence=0.0,
            ai_citations=[],
            status=payload.status,
            manual_answer_text=payload.manual_answer_text,
            manual_citations=[c.model_dump() for c in (payload.manual_citations or [])] or None,
            version=1,
            stale=False,
            created_at=now,
            updated_at=now,
        )
    else:
        row = existing
        row.status = payload.status
        row.manual_answer_text = payload.manual_answer_text
        row.manual_citations = [c.model_dump() for c in (payload.manual_citations or [])] or None
        row.version += 1
        row.updated_at = now

    repo.upsert_answer((payload.project_id, payload.question_id), row)
    return {"ok": True}

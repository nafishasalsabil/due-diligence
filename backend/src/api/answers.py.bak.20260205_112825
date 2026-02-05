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
from src.services.answer_batch import generate_all_answers_and_persist

def _generate_single_answer_core(project_id: str, question_id: str) -> dict:
    """
    Core single-answer generator used by both /generate-single-answer and /generate-all-answers.
    Must PERSIST into project answers exactly like the single-answer endpoint does.
    """
    # TODO: move the internal logic from the /generate-single-answer route into here.
    # It should end by returning the same 'answer' dict (with citations/confidence/etc).
    raise NotImplementedError


router = APIRouter()

@router.post("/generate-single-answer")
def generate_single_answer(payload: GenerateSingleAnswerRequest, request: Request):
    repo: Repo = request.app.state.repo

    # Placeholder generation
    now = utc_now_iso()
    row = AnswerRow(
        answer_id=new_id(),
        project_id=payload.project_id,
        question_id=payload.question_id,
        ai_answer_text="Placeholder AI answer (real retrieval+LLM later).",
        ai_is_answerable=False,
        ai_confidence=0.10,
        ai_citations=[],
        status=AnswerStatus.GENERATED,
        manual_answer_text=None,
        manual_citations=None,
        version=1,
        stale=False,
        created_at=now,
        updated_at=now,
    )
    repo.upsert_answer((payload.project_id, payload.question_id), row)
    return {"answer": row.__dict__}

@router.post("/generate-all-answers")
def generate_all_answers_and_persist(payload: GenerateAllAnswersRequest, request: Request):
    repo: Repo = request.app.state.repo
    project = repo.get_project(payload.project_id)
    if project is None:
        raise ValueError(f"project not found: {payload.project_id}")

    # generate answers for all questions, persist into repo using the SAME path as single-answer
    questions = sorted(project.questions, key=lambda q: q.order)
    generated = 0
    for q in questions:
        if payload.only_stale:
            existing = repo.get_answer(payload.project_id, q.question_id)
            if existing is not None and getattr(existing, 'stale', False) is False:
                continue

        # Reuse single-answer generator (it already calls repo.upsert_answer).
        generate_single_answer(
            GenerateSingleAnswerRequest(project_id=payload.project_id, question_id=q.question_id)
        )
        generated += 1

    return {"project_id": payload.project_id, "generated_count": generated, "only_stale": payload.only_stale}
@router.post("/update-answer")
def update_answer(payload: UpdateAnswerRequest, request: Request):
    repo: Repo = request.app.state.repo
    existing = repo.get_answer(payload.project_id, payload.question_id)
    now = utc_now_iso()

    if existing is None:
        # create minimal if it doesn't exist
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

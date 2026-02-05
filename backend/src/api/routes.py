from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from src.models.schemas import (
    AsyncResponse,
    CreateProjectRequest,
    GenerateAllAnswersRequest,
    GenerateSingleAnswerRequest,
    IndexDocumentRequest,
    ProjectInfoResponse,
    ProjectStatusResponse,
    RequestInfo,
    UpdateAnswerRequest,
    UpdateProjectRequest,
)
from src.storage.memory_store import STORE
from src.workers.request_tracker import run_async

router = APIRouter()

def _no_support_citation(qtext: str) -> dict:
    return {
        "chunk_id": "NO_SUPPORT",
        "doc_id": "NO_SUPPORT",
        "filename": "NO_SUPPORT",
        "page": 0,
        "start_char": 0,
        "end_char": 0,
        "text_snippet": f"No supporting evidence found for question: {qtext[:120]}"
    }



@router.post("/create-project-async", response_model=AsyncResponse)
def create_project_async(payload: CreateProjectRequest) -> AsyncResponse:
    rid = STORE.new_request()

    def _create():
        proj = STORE.create_project(payload.name, payload.questionnaire_uri, payload.scope)
        return {"project_id": proj.project_id, "questions": len(proj.questions)}

    run_async(rid, _create)
    return AsyncResponse(request_id=rid)


@router.post("/update-project-async", response_model=AsyncResponse)
def update_project_async(payload: UpdateProjectRequest) -> AsyncResponse:
    rid = STORE.new_request()

    def _upd():
        proj = STORE.update_project(
            payload.project_id,
            name=payload.name,
            questionnaire_uri=payload.questionnaire_uri,
            scope=payload.scope,
            config=payload.config,
        )
        return {"project_id": proj.project_id, "questions": len(proj.questions)}

    run_async(rid, _upd)
    return AsyncResponse(request_id=rid)



@router.post("/index-document-async", response_model=AsyncResponse)
def index_document_async(payload: IndexDocumentRequest) -> AsyncResponse:
    rid = STORE.new_request()

    def _index():
        doc_id = STORE.index_document_pdf(payload.filename, payload.storage_uri)
        return {"indexed": True, "doc_id": doc_id, "filename": payload.filename}

    run_async(rid, _index)
    return AsyncResponse(request_id=rid)


@router.get("/get-request-status", response_model=RequestInfo)
def get_request_status(request_id: str = Query(...)) -> RequestInfo:
    if request_id not in STORE.requests:
        raise HTTPException(status_code=404, detail="request_id not found")
    return STORE.requests[request_id]


@router.get("/get-project-info", response_model=ProjectInfoResponse)
def get_project_info(project_id: str = Query(...)) -> ProjectInfoResponse:
    try:
        proj = STORE.get_project(project_id)
        return ProjectInfoResponse(project=proj)
    except KeyError:
        raise HTTPException(status_code=404, detail="project_id not found")


@router.get("/get-project-status", response_model=ProjectStatusResponse)
def get_project_status(project_id: str = Query(...)) -> ProjectStatusResponse:
    try:
        proj = STORE.get_project(project_id)
        return ProjectStatusResponse(project_id=proj.project_id, status=proj.status, outdated_reason=proj.outdated_reason)
    except KeyError:
        raise HTTPException(status_code=404, detail="project_id not found")


@router.post("/generate-all-answers", response_model=AsyncResponse)
def generate_all_answers(payload: GenerateAllAnswersRequest) -> AsyncResponse:
    rid = STORE.new_request()

    def _gen():
        proj = STORE.get_project(payload.project_id)
        # Simple retrieval-based stub generation with citations + confidence
        for ans in proj.answers:
            qtext = next((q.text for q in proj.questions if q.question_id == ans.question_id), ans.question_id)
            hits = STORE.index.search(qtext, top_k=3)

            if not hits:
                ans.ai_is_answerable = False
                ans.ai_confidence = 0.05
                ans.ai_answer_text = "Not enough information found in indexed documents."
                ans.ai_citations = [_no_support_citation(qtext)]
            else:
                best_chunk, score = hits[0]
                ans.ai_is_answerable = True
                ans.ai_confidence = min(0.95, 0.25 + score)  # demo confidence mapping
                ans.ai_answer_text = f"Based on indexed documents: {best_chunk.text_snippet}"
                ans.ai_citations = [best_chunk.model_dump()]

        # If it was outdated, mark active after regeneration (typical behavior)
        proj.status = proj.status if proj.status != proj.status.OUTDATED else proj.status.ACTIVE
        proj.outdated_reason = None
        return {"project_id": proj.project_id, "generated": len(proj.answers)}

    run_async(rid, _gen)
    return AsyncResponse(request_id=rid)


@router.post("/generate-single-answer")
def generate_single_answer(payload: GenerateSingleAnswerRequest):
    try:
        proj = STORE.get_project(payload.project_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="project_id not found")

    target = next((a for a in proj.answers if a.question_id == payload.question_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="question_id not found")

    qtext = next((q.text for q in proj.questions if q.question_id == payload.question_id), payload.question_id)
    hits = STORE.index.search(qtext, top_k=3)

    if not hits:
        target.ai_is_answerable = False
        target.ai_confidence = 0.05
        target.ai_answer_text = "Not enough information found in indexed documents."
        target.ai_citations = [_no_support_citation(qtext)]
    else:
        best_chunk, score = hits[0]
        target.ai_is_answerable = True
        target.ai_confidence = min(0.95, 0.25 + score)
        target.ai_answer_text = f"Based on indexed documents: {best_chunk.text_snippet}"
        target.ai_citations = [best_chunk.model_dump()]

    return {
        "answer": {
            "answer_id": f"{payload.project_id}:{payload.question_id}",
            "project_id": payload.project_id,
            "question_id": payload.question_id,
            "ai_answer_text": target.ai_answer_text,
            "ai_is_answerable": target.ai_is_answerable,
            "ai_confidence": target.ai_confidence,
            "ai_citations": target.ai_citations,
            "status": target.status,
            "manual_answer_text": target.manual_answer_text,
            "manual_citations": target.manual_citations,
            "version": 1,
            "stale": False,
        }
    }


ALLOWED_TRANSITIONS = {
  None: {"GENERATED","CONFIRMED","REJECTED","MANUAL_UPDATED","MISSING_DATA"},
  "GENERATED": {"GENERATED","CONFIRMED","REJECTED","MANUAL_UPDATED","MISSING_DATA"},
  "CONFIRMED": {"CONFIRMED","MANUAL_UPDATED","MISSING_DATA"},
  "REJECTED": {"REJECTED","MANUAL_UPDATED","MISSING_DATA"},
  "MANUAL_UPDATED": {"MANUAL_UPDATED","CONFIRMED","REJECTED","MISSING_DATA"},
  "MISSING_DATA": {"MISSING_DATA","MANUAL_UPDATED","CONFIRMED","REJECTED"},
}



@router.post("/update-answer")
def update_answer(payload: UpdateAnswerRequest):
    try:
        # Fetch project first (used by 409-B)
        proj = STORE.get_project(payload.project_id)

        # ---- 409 rules (AnswerStatus state constraints) ----
        # ---- 409-TRANSITION rules (blocked status transitions) ----
        current = next((a for a in proj.answers if a.question_id == payload.question_id), None)
        cur_status = getattr(current, "status", None) if current else None

        # Allowed transitions by current status
        allowed = {
            None: {"GENERATED", "CONFIRMED", "REJECTED", "MANUAL_UPDATED", "MISSING_DATA"},
            "GENERATED": {"CONFIRMED", "REJECTED", "MANUAL_UPDATED", "MISSING_DATA"},
            "MISSING_DATA": {"MANUAL_UPDATED", "CONFIRMED", "REJECTED"},
            "REJECTED": {"MANUAL_UPDATED", "CONFIRMED"},
            "CONFIRMED": {"MANUAL_UPDATED"},
            "MANUAL_UPDATED": {"MANUAL_UPDATED", "CONFIRMED", "REJECTED", "MISSING_DATA"},
        }

        target = str(payload.status)
        cur = str(cur_status) if cur_status is not None else None
        ok = target in allowed.get(cur, set())

        if not ok:
            raise HTTPException(
                status_code=409,
                detail=f"Invalid status transition: {cur or 'None'} -> {target}"
            )

        # 409-A: MANUAL_UPDATED requires manual_answer_text
        if payload.status == payload.status.MANUAL_UPDATED:
            if not (payload.manual_answer_text or "").strip():
                raise HTTPException(status_code=409, detail="MANUAL_UPDATED requires manual_answer_text")

        # 409-B: CONFIRMED requires some content (manual OR ai)
        if payload.status == payload.status.CONFIRMED:
            current = next((a for a in proj.answers if a.question_id == payload.question_id), None)
            ai_txt = (getattr(current, "ai_answer_text", "") or "") if current else ""
            man_txt = (payload.manual_answer_text or "").strip()
            if not man_txt and not ai_txt.strip():
                raise HTTPException(status_code=409, detail="CONFIRMED requires non-empty manual_answer_text or ai_answer_text")

        # Apply update
        STORE.update_answer(payload.project_id, payload.question_id, payload.status, payload.manual_answer_text)
        return {"ok": True}
    except KeyError:
        raise HTTPException(status_code=404, detail="project_id not found")


@router.get("/debug-index")
def debug_index():
    return {"docs": len(STORE.index.docs), "chunks": len(getattr(STORE.index, "_chunk_lookup", []))}

@router.post("/evaluate-project")
def evaluate_project(payload: dict):
    """
    Minimal evaluation:
    - compares AI answer text vs human (manual) answer text per question
    - score: Jaccard overlap of token sets (0..1)
    - explanation: "high/medium/low overlap" + missing fields warnings
    """
    project_id = payload.get("project_id")
    if not project_id:
        raise HTTPException(status_code=422, detail="project_id is required")

    proj = STORE.get_project(project_id)

    def toks(s: str) -> set[str]:
        import re
        return set([t for t in re.findall(r"[a-zA-Z0-9]+", (s or "").lower()) if len(t) > 2])

    per = []
    total = 0.0
    n = 0

    for ans in proj.answers:
        ai = getattr(ans, "ai_answer_text", "") or ""
        human = getattr(ans, "manual_answer_text", "") or ""

        ai_set = toks(ai)
        hu_set = toks(human)

        if not human.strip():
            score = 0.0
            explanation = "No human ground-truth (manual answer) provided."
        else:
            inter = len(ai_set & hu_set)
            uni = len(ai_set | hu_set) or 1
            score = inter / uni
            if score >= 0.6:
                explanation = "High lexical overlap."
            elif score >= 0.3:
                explanation = "Medium lexical overlap."
            else:
                explanation = "Low lexical overlap."

        per.append(
            {
                "question_id": ans.question_id,
                "score": round(score, 4),
                "explanation": explanation,
            }
        )
        total += score
        n += 1

    agg = round((total / n) if n else 0.0, 4)
    return {"project_id": proj.project_id, "aggregate_score": agg, "per_question": per}

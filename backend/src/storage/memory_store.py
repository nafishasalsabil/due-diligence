from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import time
import uuid


# ----------------------------
# Core stored entities
# ----------------------------

@dataclass
class StoredRequest:
    request_id: str
    status: str  # PENDING | RUNNING | SUCCEEDED | FAILED
    created_at: str
    updated_at: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


@dataclass
class StoredDocument:
    doc_id: str
    filename: str
    storage_uri: str
    mime_type: str
    created_at: str


@dataclass
class StoredChunk:
    chunk_id: str
    doc_id: str
    text: str
    page: Optional[int] = None
    bbox: Optional[List[float]] = None  # [x0,y0,x1,y1] if available


@dataclass
class StoredProject:
    project_id: str
    name: str
    questionnaire_uri: str
    scope: str  # ALL_DOCS, etc.
    config: Dict[str, Any]
    status: str  # READY | OUTDATED | etc.
    created_at: str
    updated_at: str


@dataclass
class StoredAnswer:
    project_id: str
    question_id: str
    ai_answer: Optional[str] = None
    ai_confidence: Optional[float] = None
    ai_citations: List[Dict[str, Any]] = field(default_factory=list)
    manual_answer: Optional[str] = None
    status: str = "DRAFT"  # DRAFT | NEEDS_REVIEW | APPROVED | etc.
    updated_at: str = ""


def _now_iso() -> str:
    # simple stable ISO-ish timestamp; good enough for the demo
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())


# ----------------------------
# In-memory store (demo)
# ----------------------------

class MemoryStore:
    """
    Minimal in-memory persistence for the demo.
    This is intentionally non-durable; restarting the server clears state.
    """

    def __init__(self) -> None:
        self.requests: Dict[str, StoredRequest] = {}
        self.documents: Dict[str, StoredDocument] = {}
        self.chunks_by_doc: Dict[str, List[StoredChunk]] = {}
        self.projects: Dict[str, StoredProject] = {}
        self.answers: Dict[Tuple[str, str], StoredAnswer] = {}  # (project_id, question_id)

    # ---- requests ----
    def create_request(self) -> StoredRequest:
        rid = str(uuid.uuid4())
        now = _now_iso()
        req = StoredRequest(
            request_id=rid,
            status="PENDING",
            created_at=now,
            updated_at=now,
            result=None,
            error=None,
        )
        self.requests[rid] = req
        return req

    def set_request_running(self, request_id: str) -> None:
        req = self.requests[request_id]
        req.status = "RUNNING"
        req.updated_at = _now_iso()

    def set_request_succeeded(self, request_id: str, result: Dict[str, Any]) -> None:
        req = self.requests[request_id]
        req.status = "SUCCEEDED"
        req.result = result
        req.error = None
        req.updated_at = _now_iso()

    def set_request_failed(self, request_id: str, error: str) -> None:
        req = self.requests[request_id]
        req.status = "FAILED"
        req.result = None
        req.error = error
        req.updated_at = _now_iso()

    def get_request(self, request_id: str) -> Optional[StoredRequest]:
        return self.requests.get(request_id)

    # ---- documents/chunks ----
    def add_document(self, filename: str, storage_uri: str, mime_type: str) -> StoredDocument:
        did = str(uuid.uuid4())
        doc = StoredDocument(
            doc_id=did,
            filename=filename,
            storage_uri=storage_uri,
            mime_type=mime_type,
            created_at=_now_iso(),
        )
        self.documents[did] = doc
        self.chunks_by_doc.setdefault(did, [])
        return doc

    def add_chunks(self, doc_id: str, chunks: List[StoredChunk]) -> None:
        self.chunks_by_doc[doc_id] = list(chunks)

    def all_chunks(self) -> List[StoredChunk]:
        out: List[StoredChunk] = []
        for lst in self.chunks_by_doc.values():
            out.extend(lst)
        return out

    # ---- projects ----
    def add_project(self, name: str, questionnaire_uri: str, scope: str, config: Dict[str, Any]) -> StoredProject:
        pid = str(uuid.uuid4())
        now = _now_iso()
        proj = StoredProject(
            project_id=pid,
            name=name,
            questionnaire_uri=questionnaire_uri,
            scope=scope,
            config=config,
            status="READY",
            created_at=now,
            updated_at=now,
        )
        self.projects[pid] = proj
        return proj

    def mark_all_docs_projects_outdated(self) -> None:
        now = _now_iso()
        for p in self.projects.values():
            if p.scope == "ALL_DOCS":
                p.status = "OUTDATED"
                p.updated_at = now

    # ---- answers ----
    def upsert_ai_answer(
        self,
        project_id: str,
        question_id: str,
        ai_answer: str,
        confidence: float,
        citations: List[Dict[str, Any]],
    ) -> StoredAnswer:
        key = (project_id, question_id)
        ans = self.answers.get(key) or StoredAnswer(project_id=project_id, question_id=question_id)
        ans.ai_answer = ai_answer
        ans.ai_confidence = confidence
        ans.ai_citations = citations
        ans.updated_at = _now_iso()
        self.answers[key] = ans
        return ans

    def set_manual_answer(self, project_id: str, question_id: str, manual_answer: str) -> StoredAnswer:
        key = (project_id, question_id)
        ans = self.answers.get(key) or StoredAnswer(project_id=project_id, question_id=question_id)
        ans.manual_answer = manual_answer
        ans.updated_at = _now_iso()
        self.answers[key] = ans
        return ans

    def list_project_answers(self, project_id: str) -> List[StoredAnswer]:
        return [a for (pid, _), a in self.answers.items() if pid == project_id]


# ---- REQUIRED by routes.py ----
STORE = MemoryStore()

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class RequestStatus(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class ProjectStatus(str, Enum):
    ACTIVE = "ACTIVE"
    OUTDATED = "OUTDATED"
    PROCESSING = "PROCESSING"


class ProjectScope(str, Enum):
    ALL_DOCS = "ALL_DOCS"
    SELECTED_DOCS = "SELECTED_DOCS"


class AnswerStatus(str, Enum):
    GENERATED = "GENERATED"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"
    MANUAL_UPDATED = "MANUAL_UPDATED"
    MISSING_DATA = "MISSING_DATA"


class AsyncResponse(BaseModel):
    request_id: str


class RequestInfo(BaseModel):
    request_id: str
    status: RequestStatus
    created_at: datetime
    updated_at: datetime
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class CreateProjectRequest(BaseModel):
    name: str
    questionnaire_uri: str
    scope: ProjectScope = ProjectScope.ALL_DOCS
    config: Dict[str, Any] = Field(default_factory=dict)


class UpdateProjectRequest(BaseModel):
    project_id: str
    name: str | None = None
    questionnaire_uri: str | None = None
    scope: ProjectScope | None = None
    config: dict | None = None


class IndexDocumentRequest(BaseModel):
    filename: str
    storage_uri: str
    mime_type: str


class GenerateAllAnswersRequest(BaseModel):
    project_id: str


class GenerateSingleAnswerRequest(BaseModel):
    project_id: str
    question_id: str


class UpdateAnswerRequest(BaseModel):
    project_id: str
    question_id: str
    status: AnswerStatus
    manual_answer_text: Optional[str] = None
    manual_citations: Optional[List[Dict[str, Any]]] = None


class QuestionModel(BaseModel):
    question_id: str
    order: int
    text: str


class CitationChunk(BaseModel):
    chunk_id: str
    doc_id: str
    filename: str
    page: int
    start_char: int
    end_char: int
    text_snippet: str


class AnswerModel(BaseModel):
    question_id: str

    ai_answer_text: str = ""
    ai_is_answerable: bool = False
    ai_confidence: float = 0.0
    ai_citations: List[Dict[str, Any]] = Field(default_factory=list)

    status: AnswerStatus = AnswerStatus.GENERATED
    manual_answer_text: Optional[str] = None
    manual_citations: Optional[List[Dict[str, Any]]] = None


class ProjectModel(BaseModel):
    project_id: str
    name: str
    questionnaire_uri: str
    scope: ProjectScope = ProjectScope.ALL_DOCS
    status: ProjectStatus = ProjectStatus.ACTIVE
    outdated_reason: Optional[str] = None

    questions: List[QuestionModel] = Field(default_factory=list)
    answers: List[AnswerModel] = Field(default_factory=list)


class ProjectInfoResponse(BaseModel):
    project: ProjectModel


class ProjectStatusResponse(BaseModel):
    project_id: str
    status: ProjectStatus
    outdated_reason: Optional[str] = None

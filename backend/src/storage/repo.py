from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from src.models.enums import AnswerStatus, ProjectStatus, RequestStatus
from src.utils.time import utc_now_iso

@dataclass
class RequestRow:
    request_id: str
    status: RequestStatus
    created_at: str
    updated_at: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

@dataclass
class ProjectRow:
    project_id: str
    name: str
    questionnaire_uri: str
    status: ProjectStatus
    config: Dict[str, Any]
    config_version: int
    created_at: str
    updated_at: str
    outdated_reason: Optional[str] = None

@dataclass
class AnswerRow:
    answer_id: str
    project_id: str
    question_id: str
    ai_answer_text: str
    ai_is_answerable: bool
    ai_confidence: float
    ai_citations: list
    status: AnswerStatus
    manual_answer_text: Optional[str]
    manual_citations: Optional[list]
    version: int
    stale: bool
    created_at: str
    updated_at: str

class Repo:
    def __init__(self) -> None:
        self.requests: Dict[str, RequestRow] = {}
        self.projects: Dict[str, ProjectRow] = {}
        self.answers: Dict[Tuple[str, str], AnswerRow] = {}  # (project_id, question_id)

    # ---- requests ----
    def create_request(self, request_id: str) -> None:
        now = utc_now_iso()
        self.requests[request_id] = RequestRow(
            request_id=request_id, status=RequestStatus.QUEUED, created_at=now, updated_at=now
        )

    def update_request(self, request_id: str, status: RequestStatus, result=None, error=None) -> None:
        r = self.requests[request_id]
        r.status = status
        r.updated_at = utc_now_iso()
        r.result = result
        r.error = error

    def get_request(self, request_id: str) -> RequestRow:
        return self.requests[request_id]

    # ---- projects ----
    def create_project(self, project_id: str, name: str, questionnaire_uri: str, config: Dict[str, Any]) -> None:
        now = utc_now_iso()
        self.projects[project_id] = ProjectRow(
            project_id=project_id,
            name=name,
            questionnaire_uri=questionnaire_uri,
            status=ProjectStatus.PARSING_QUESTIONNAIRE,
            config=config,
            config_version=1,
            created_at=now,
            updated_at=now,
        )

    def get_project(self, project_id: str) -> ProjectRow:
        return self.projects[project_id]

    def update_project(self, project_id: str, name=None, questionnaire_uri=None, config=None) -> None:
        p = self.projects[project_id]
        if name is not None:
            p.name = name
        if questionnaire_uri is not None:
            p.questionnaire_uri = questionnaire_uri
        if config is not None:
            p.config = config
            p.config_version += 1
        p.updated_at = utc_now_iso()

    def set_project_status(self, project_id: str, status: ProjectStatus, outdated_reason: Optional[str] = None) -> None:
        p = self.projects[project_id]
        p.status = status
        p.outdated_reason = outdated_reason
        p.updated_at = utc_now_iso()

    # ---- answers ----
    def upsert_answer(self, key: Tuple[str, str], row: AnswerRow) -> None:
        self.answers[key] = row

    def get_answer(self, project_id: str, question_id: str) -> Optional[AnswerRow]:
        return self.answers.get((project_id, question_id))

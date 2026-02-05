from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Optional
from uuid import uuid4

from src.models.schemas import (
    AnswerModel,
    AnswerStatus,
    ProjectModel,
    ProjectScope,
    ProjectStatus,
    RequestInfo,
    RequestStatus,
)
from src.services.index_store import InMemoryIndex
from src.services.questionnaire_parser import parse_questionnaire_pdf
from src.utils.paths import resolve_repo_path


@dataclass
class MemoryStore:
    projects: Dict[str, ProjectModel] = field(default_factory=dict)
    requests: Dict[str, RequestInfo] = field(default_factory=dict)
    index: InMemoryIndex = field(default_factory=InMemoryIndex)

    def new_request(self) -> str:
        rid = str(uuid4())
        now = datetime.utcnow()
        self.requests[rid] = RequestInfo(
            request_id=rid,
            status=RequestStatus.QUEUED,
            created_at=now,
            updated_at=now,
            result=None,
            error=None,
        )
        return rid

    def set_request_status(self, request_id: str, status: RequestStatus, result=None, error: Optional[str] = None) -> None:
        req = self.requests[request_id]
        req.status = status
        req.updated_at = datetime.utcnow()
        req.result = result
        req.error = error

    def create_project(self, name: str, questionnaire_uri: str, scope: ProjectScope) -> ProjectModel:
        pid = str(uuid4())

        # Parse ILPA questionnaire PDF into questions
        questions = parse_questionnaire_pdf(resolve_repo_path(questionnaire_uri))

        answers = [AnswerModel(question_id=q.question_id, status=AnswerStatus.GENERATED) for q in questions]

        proj = ProjectModel(
            project_id=pid,
            name=name,
            questionnaire_uri=questionnaire_uri,
            scope=scope,
            status=ProjectStatus.ACTIVE,
            questions=questions,
            answers=answers,
        )
        self.projects[pid] = proj
        return proj

    def get_project(self, project_id: str) -> ProjectModel:
        if project_id not in self.projects:
            raise KeyError(f"Project not found: {project_id}")
        return self.projects[project_id]


    def update_project(
        self,
        project_id: str,
        *,
        name: str | None = None,
        questionnaire_uri: str | None = None,
        scope: ProjectScope | None = None,
        config: dict | None = None,
    ) -> ProjectModel:
        proj = self.get_project(project_id)

        if name is not None:
            proj.name = name
        if questionnaire_uri is not None:
            proj.questionnaire_uri = questionnaire_uri
            # re-parse questionnaire and reset answers to match new questions
            questions = parse_questionnaire_pdf(resolve_repo_path(questionnaire_uri))
            proj.questions = questions
            proj.answers = [AnswerModel(question_id=q.question_id, status=AnswerStatus.GENERATED) for q in questions]

        if scope is not None:
            proj.scope = scope
        if config is not None:
            # ProjectModel may or may not have config; set if present
            if hasattr(proj, "config"):
                setattr(proj, "config", config)

        # if project was OUTDATED, keep it OUTDATED until regen; otherwise keep as-is
        return proj

    def update_answer(self, project_id: str, question_id: str, status: AnswerStatus, manual_answer_text: Optional[str]) -> None:
        proj = self.get_project(project_id)
        found = None
        for a in proj.answers:
            if a.question_id == question_id:
                found = a
                break
        if not found:
            found = AnswerModel(question_id=question_id)
            proj.answers.append(found)

        found.status = status
        found.manual_answer_text = manual_answer_text

    def index_document_pdf(self, filename: str, storage_uri: str) -> str:
        doc_id = self.index.index_pdf(filename=filename, path=resolve_repo_path(storage_uri))

        # Spec: new docs mark ALL_DOCS projects OUTDATED
        for p in self.projects.values():
            if p.scope == ProjectScope.ALL_DOCS:
                p.status = ProjectStatus.OUTDATED
                p.outdated_reason = "New documents indexed; ALL_DOCS project is now OUTDATED. Regenerate answers."
        return doc_id


STORE = MemoryStore()

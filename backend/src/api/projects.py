from fastapi import APIRouter, BackgroundTasks, Request

from src.models.enums import ProjectStatus, RequestStatus
from src.models.schemas import (
    AsyncResponse,
    CreateProjectAsyncRequest,
    UpdateProjectAsyncRequest,
)
from src.storage.repo import Repo
from src.utils.ids import new_id
from src.workers.request_tracker import Worker

router = APIRouter()

def _create_project_job(repo: Repo, request_id: str, project_id: str, payload: CreateProjectAsyncRequest) -> None:
    repo.update_request(request_id, RequestStatus.RUNNING)
    try:
        # Create project row (minimal)
        repo.create_project(project_id, payload.name, payload.questionnaire_uri, payload.config)

        # Placeholder: questionnaire parsing would happen here
        repo.set_project_status(project_id, ProjectStatus.READY_TO_GENERATE)

        repo.update_request(request_id, RequestStatus.SUCCEEDED, result={"project_id": project_id})
    except Exception as e:
        repo.update_request(request_id, RequestStatus.FAILED, error=str(e))

def _update_project_job(repo: Repo, request_id: str, payload: UpdateProjectAsyncRequest) -> None:
    repo.update_request(request_id, RequestStatus.RUNNING)
    try:
        repo.update_project(
            payload.project_id,
            name=payload.name,
            questionnaire_uri=payload.questionnaire_uri,
            config=payload.config,
        )
        repo.update_request(request_id, RequestStatus.SUCCEEDED, result={"project_id": payload.project_id})
    except Exception as e:
        repo.update_request(request_id, RequestStatus.FAILED, error=str(e))

@router.post("/create-project-async", response_model=AsyncResponse)
def create_project_async(payload: CreateProjectAsyncRequest, bg: BackgroundTasks, request: Request):
    repo: Repo = request.app.state.repo
    worker: Worker = request.app.state.worker

    request_id = new_id()
    project_id = new_id()

    repo.create_request(request_id)
    worker.run(bg, _create_project_job, repo, request_id, project_id, payload)
    return AsyncResponse(request_id=request_id)

@router.post("/update-project-async", response_model=AsyncResponse)
def update_project_async(payload: UpdateProjectAsyncRequest, bg: BackgroundTasks, request: Request):
    repo: Repo = request.app.state.repo
    worker: Worker = request.app.state.worker

    request_id = new_id()
    repo.create_request(request_id)

    worker.run(bg, _update_project_job, repo, request_id, payload)
    return AsyncResponse(request_id=request_id)

@router.get("/get-project-info")
def get_project_info(project_id: str, request: Request):
    repo: Repo = request.app.state.repo
    p = repo.get_project(project_id)
    return {"project": p.__dict__}

@router.get("/get-project-status")
def get_project_status(project_id: str, request: Request):
    repo: Repo = request.app.state.repo
    p = repo.get_project(project_id)
    return {"project_id": p.project_id, "status": p.status, "outdated_reason": p.outdated_reason}

from fastapi import APIRouter, Request
from src.models.schemas import RequestInfo
from src.storage.repo import Repo

router = APIRouter()

@router.get("/get-request-status", response_model=RequestInfo)
def get_request_status(request_id: str, request: Request):
    repo: Repo = request.app.state.repo
    row = repo.get_request(request_id)
    return RequestInfo(**row.__dict__)

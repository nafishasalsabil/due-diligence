from fastapi import APIRouter, BackgroundTasks, Request

from src.models.enums import RequestStatus
from src.models.schemas import AsyncResponse, IndexDocumentAsyncRequest
from src.storage.repo import Repo
from src.storage.memory_store import STORE
from src.utils.ids import new_id
from src.workers.request_tracker import Worker

router = APIRouter()

def _index_document_job(repo: Repo, request_id: str, payload: IndexDocumentAsyncRequest) -> None:
    repo.update_request(request_id, RequestStatus.RUNNING)
    try:
        # Real indexing into STORE.index (which is also attached to repo.index in app.py)
        doc_id = STORE.index_document_pdf(filename=payload.filename, storage_uri=payload.storage_uri)

        repo.update_request(
            request_id,
            RequestStatus.SUCCEEDED,
            result={
                "indexed": True,
                "doc_id": doc_id,
                "filename": payload.filename,
                "storage_uri": payload.storage_uri,
                "chunks": len(STORE.index._chunk_lookup),
            },
        )
    except Exception as e:
        repo.update_request(request_id, RequestStatus.FAILED, error=str(e))

@router.post("/index-document-async", response_model=AsyncResponse)
def index_document_async(payload: IndexDocumentAsyncRequest, bg: BackgroundTasks, request: Request):
    repo: Repo = request.app.state.repo
    worker: Worker = request.app.state.worker

    request_id = new_id()
    repo.create_request(request_id)

    worker.run(bg, _index_document_job, repo, request_id, payload)
    return AsyncResponse(request_id=request_id)

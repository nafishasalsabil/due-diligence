from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import router
from src.storage.repo import Repo
from src.storage.memory_store import STORE

app = FastAPI(title="Questionnaire Agent API")


from src.services.bootstrap_index import bootstrap_index_from_manifest

@app.on_event("startup")
def _bootstrap_index_on_startup():
    # Rebuild in-memory index from data/index_manifest.json on every restart
    summary = bootstrap_index_from_manifest()
    print("[bootstrap_index]", summary)

# ---- in-memory state (minimal demo wiring)
app.state.repo = Repo()
# attach the indexing engine (built on STORE) so answers/indexing can retrieve
app.state.repo.index = STORE.index
# keep STORE accessible if any endpoints still use it
app.state.store = STORE

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# @app.get("/health")
# def health_check() -> dict:
#     return {"status": "ok"}

app.include_router(router)

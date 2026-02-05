from __future__ import annotations

import json
import time
import urllib.request
import urllib.error
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List, Tuple


BASE_URL = "http://127.0.0.1:8000"
POLL_INTERVAL_SEC = 1.0
POLL_TIMEOUT_SEC = 600.0  # 10 minutes


@dataclass
class RequestInfo:
    request_id: str
    status: str
    result: Optional[dict]
    error: Optional[str]


def _http_json(method: str, url: str, payload: Optional[dict] = None) -> dict:
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"HTTP {e.code} {e.reason} for {url}: {body}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Connection error for {url}: {e}") from e


def wait_for_health() -> None:
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            res = _http_json("GET", f"{BASE_URL}/health")
            if res.get("status") == "ok":
                print("OK: backend health")
                return
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError("Backend /health did not become ready within 30s")


def get_request_status(request_id: str) -> RequestInfo:
    res = _http_json("GET", f"{BASE_URL}/get-request-status?request_id={request_id}")
    return RequestInfo(
        request_id=res["request_id"],
        status=res["status"],
        result=res.get("result"),
        error=res.get("error"),
    )


def poll_request(request_id: str, label: str) -> RequestInfo:
    deadline = time.time() + POLL_TIMEOUT_SEC
    while time.time() < deadline:
        info = get_request_status(request_id)
        if info.status in ("SUCCEEDED", "FAILED"):
            if info.status == "FAILED":
                raise RuntimeError(f"{label} FAILED: {info.error}")
            return info
        time.sleep(POLL_INTERVAL_SEC)
    raise RuntimeError(f"{label} timed out after {POLL_TIMEOUT_SEC}s")


def index_document_async(filename: str, storage_uri: str, mime_type: str = "application/pdf") -> str:
    res = _http_json(
        "POST",
        f"{BASE_URL}/index-document-async",
        {"filename": filename, "storage_uri": storage_uri, "mime_type": mime_type},
    )
    return res["request_id"]


def create_project_async(name: str, questionnaire_uri: str, scope: str = "ALL_DOCS") -> str:
    res = _http_json(
        "POST",
        f"{BASE_URL}/create-project-async",
        {"name": name, "questionnaire_uri": questionnaire_uri, "scope": scope, "config": {}},
    )
    return res["request_id"]


def generate_all_answers(project_id: str) -> str:
    res = _http_json(
        "POST",
        f"{BASE_URL}/generate-all-answers",
        {"project_id": project_id, "only_stale": False},
    )
    return res["request_id"]


def find_data_dir() -> Path:
    """
    Robustly locate the folder that contains:
      data/ILPA_Due_Diligence_Questionnaire_v1.2.pdf
    Supports nested repo layouts like:
      due-diligence/DueDiligence/data/...
    """
    ilpa = "ILPA_Due_Diligence_Questionnaire_v1.2.pdf"
    here = Path(__file__).resolve()

    # Search upwards for /data/ILPA...
    for parent in [here] + list(here.parents):
        cand = parent / "data" / ilpa
        if cand.exists():
            return parent / "data"

        cand2 = parent / "DueDiligence" / "data" / ilpa
        if cand2.exists():
            return parent / "DueDiligence" / "data"

    raise RuntimeError("Could not locate data/ containing ILPA_Due_Diligence_Questionnaire_v1.2.pdf")


def main() -> None:
    data_dir = find_data_dir()

    questionnaire = data_dir / "ILPA_Due_Diligence_Questionnaire_v1.2.pdf"
    if not questionnaire.exists():
        raise RuntimeError(f"Questionnaire not found: {questionnaire}")

    # Reference docs = all other PDFs
    ref_pdfs = sorted([p for p in data_dir.glob("*.pdf") if p.name != questionnaire.name])
    if not ref_pdfs:
        raise RuntimeError(f"No reference PDFs found in {data_dir}")

    wait_for_health()

    print(f"Indexing {len(ref_pdfs)} reference PDFs...")
    index_requests: List[Tuple[str, str]] = []
    for p in ref_pdfs:
        req_id = index_document_async(
            filename=p.name,
            storage_uri=str(p.resolve()),  # ABSOLUTE path => no cwd issues
            mime_type="application/pdf",
        )
        index_requests.append((p.name, req_id))
        print(f"  queued index: {p.name} -> {req_id}")

    for name, req_id in index_requests:
        poll_request(req_id, f"index {name}")
        print(f"  OK: indexed {name}")

    print("Creating project (ALL_DOCS)...")
    create_req = create_project_async(
        name="ILPA Demo",
        questionnaire_uri=str(questionnaire.resolve()),  # ABSOLUTE path
        scope="ALL_DOCS",
    )
    create_info = poll_request(create_req, "create project")

    project_id = None
    if create_info.result:
        project_id = create_info.result.get("project_id") or create_info.result.get("projectId")
    if not project_id:
        raise RuntimeError(f"Project created but project_id missing in result: {create_info.result}")

    print(f"OK: project_id = {project_id}")

    print("Generating all answers...")
    gen_req = generate_all_answers(str(project_id))
    gen_info = poll_request(gen_req, "generate all answers")
    print(f"OK: generated. result = {gen_info.result}")

    print("\nDONE ✅")
    print(f"project_id: {project_id}")
    print("Next: in frontend → paste project_id → Fetch Project Info (or auto-refresh after SUCCEEDED).")


if __name__ == "__main__":
    main()

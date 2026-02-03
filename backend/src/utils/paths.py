from __future__ import annotations

from pathlib import Path


def _find_repo_root(start: Path) -> Path:
    """
    Walk upwards looking for a directory that contains BOTH:
      - data/
      - backend/
    This matches your repo layout: DueDiligence/{data, backend, frontend}
    """
    cur = start.resolve()
    for _ in range(12):
        if (cur / "data").is_dir() and (cur / "backend").is_dir():
            return cur
        cur = cur.parent
    # fallback: parent of backend
    return start.resolve().parent


def resolve_repo_path(user_path: str) -> str:
    """
    Resolve user-provided paths like:
      - data/file.pdf
      - ../data/file.pdf
    to an absolute path under the detected repo root.
    """
    p = Path(user_path)

    if p.is_absolute():
        return str(p)

    backend_dir = Path(__file__).resolve().parents[2]  # .../DueDiligence/backend
    repo_root = _find_repo_root(backend_dir)           # .../DueDiligence

    return str((repo_root / p).resolve())

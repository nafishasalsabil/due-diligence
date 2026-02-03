from __future__ import annotations

import threading
import time
from typing import Callable

from src.models.schemas import RequestStatus
from src.storage.memory_store import STORE


def run_async(request_id: str, fn: Callable[[], dict], delay_sec: float = 0.2) -> None:
    def _job():
        try:
            STORE.set_request_status(request_id, RequestStatus.RUNNING)
            time.sleep(delay_sec)
            result = fn()
            STORE.set_request_status(request_id, RequestStatus.SUCCEEDED, result=result)
        except Exception as e:
            STORE.set_request_status(request_id, RequestStatus.FAILED, result=None, error=str(e))

    threading.Thread(target=_job, daemon=True).start()

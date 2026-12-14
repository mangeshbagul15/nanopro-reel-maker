"""In-memory job store + background job runner for the NanoPro Web Studio.

The web UI drives a 4-stage pipeline (blueprint -> voice -> frames -> encode).
Each long-running stage is executed on a background thread and the UI polls
``GET /api/jobs/{job_id}`` for status, progress, live logs and results.
"""
from __future__ import annotations

import threading
import time
import traceback
import uuid
from dataclasses import dataclass, field, asdict
from typing import Any, Callable, Dict, List, Optional


@dataclass
class Job:
    id: str
    kind: str
    status: str = "pending"           # pending | running | done | error
    progress: int = 0
    stage: str = "queued"
    message: str = ""
    logs: List[Dict[str, Any]] = field(default_factory=list)
    result: Dict[str, Any] = field(default_factory=dict)
    error: str = ""
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class JobStore:
    """Thread-safe registry of jobs and generated blueprints."""

    def __init__(self, max_logs: int = 500) -> None:
        self._jobs: Dict[str, Job] = {}
        self._blueprints: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.RLock()
        self._max_logs = max_logs

    # ---- job lifecycle -------------------------------------------------
    def create(self, kind: str) -> Job:
        with self._lock:
            job = Job(id=uuid.uuid4().hex[:12], kind=kind)
            self._jobs[job.id] = job
            return job

    def get(self, job_id: str) -> Optional[Job]:
        with self._lock:
            return self._jobs.get(job_id)

    def all(self) -> List[Job]:
        with self._lock:
            return sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)

    def update(self, job_id: str, *, progress: Optional[int] = None,
               stage: Optional[str] = None, status: Optional[str] = None,
               message: Optional[str] = None) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            if progress is not None:
                job.progress = max(0, min(100, int(progress)))
            if stage is not None:
                job.stage = stage
            if status is not None:
                job.status = status
            if message is not None:
                job.message = message
            job.updated_at = time.time()

    def log(self, job_id: str, message: str, level: str = "info") -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            job.logs.append({"t": round(time.time(), 3), "level": level, "message": str(message)})
            if len(job.logs) > self._max_logs:
                job.logs = job.logs[-self._max_logs:]
            job.updated_at = time.time()

    def finish(self, job_id: str, result: Optional[Dict[str, Any]] = None) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            job.status = "done"
            job.progress = 100
            job.stage = "done"
            if result:
                job.result.update(result)
            job.updated_at = time.time()

    def fail(self, job_id: str, error: str) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            job.status = "error"
            job.error = str(error)
            job.stage = "error"
            job.logs.append({"t": round(time.time(), 3), "level": "error", "message": str(error)})
            job.updated_at = time.time()

    # ---- blueprint reuse ----------------------------------------------
    def store_blueprint(self, blueprint_id: str, timeline: Dict[str, Any]) -> None:
        with self._lock:
            self._blueprints[blueprint_id] = timeline

    def get_blueprint(self, blueprint_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            return self._blueprints.get(blueprint_id)

    # ---- background runner --------------------------------------------
    def run_async(self, job: Job, target: Callable[[Job], None]) -> None:
        """Run ``target(job)`` on a daemon thread with error capture."""
        def _wrapper() -> None:
            self.update(job.id, status="running", stage="starting")
            self.log(job.id, f"job {job.id} ({job.kind}) started")
            try:
                target(job)
            except Exception as exc:  # noqa: BLE001 - surface everything to the UI
                self.log(job.id, traceback.format_exc(), level="error")
                self.fail(job.id, f"{type(exc).__name__}: {exc}")
        threading.Thread(target=_wrapper, name=f"nanopro-{job.kind}-{job.id}", daemon=True).start()


STORE = JobStore()

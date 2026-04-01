"""
File-backed persistent job state store with thread-safe async access.

Each job is stored as a JSON file under JOBS_DIR so that state survives
backend container restarts.  Plans are stored in a separate <job_id>.plan.json
file alongside the job file.
"""

import asyncio
import enum
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)

STEP_LABELS = {
    1: "Cloning Repository",
    2: "Checking Out Branch",
    3: "Exploring Repository",
    4: "Generating Plan",
    5: "Awaiting Approval",
    6: "Applying Changes",
    7: "Running Tests",
    8: "Committing & Pushing",
    9: "Creating PR",
    10: "Completed",
}


def _jobs_dir() -> str:
    """Resolve the job store directory at call time (not import time).
    Priority: JOB_STORE_DIR env var → settings → fallback."""
    from_env = os.environ.get("JOB_STORE_DIR", "").strip()
    if from_env:
        return from_env
    try:
        from backend.config import settings
        return settings.workspace_dir.replace("arap-workspaces", "arap-jobstore")
    except Exception:
        return "/tmp/arap-jobstore"


def _make_steps() -> list[dict]:
    return [
        {
            "step_number": n,
            "label": label,
            "status": "pending",
            "started_at": None,
            "completed_at": None,
            "duration_seconds": None,
            "details": None,
            "error": None,
        }
        for n, label in STEP_LABELS.items()
    ]


def _job_path(job_id: str) -> str:
    return os.path.join(_jobs_dir(), f"{job_id}.json")


def _plan_path(job_id: str) -> str:
    return os.path.join(_jobs_dir(), f"{job_id}.plan.json")


def _serialise(obj: Any) -> Any:
    """Recursively make obj JSON-serialisable (handles datetime, Enum, etc.)."""
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, enum.Enum):
        return obj.value
    if isinstance(obj, dict):
        return {k: _serialise(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_serialise(i) for i in obj]
    return obj


def _write_json(path: str, data: Any) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(_serialise(data), f, indent=2)
    os.replace(tmp, path)   # atomic on POSIX; best-effort on Windows


def _read_json(path: str) -> Any | None:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None


class JobStore:
    def __init__(self):
        self._lock = asyncio.Lock()
        d = _jobs_dir()
        os.makedirs(d, exist_ok=True)
        logger.info(f"JobStore initialised — persisting to {d}")

    # ------------------------------------------------------------------
    # Internal helpers (called with lock held)
    # ------------------------------------------------------------------

    def _load(self, job_id: str) -> dict | None:
        return _read_json(_job_path(job_id))

    def _save(self, job: dict) -> None:
        _write_json(_job_path(job["job_id"]), job)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def create_job(self, job_id: str, job_data: dict) -> dict:
        async with self._lock:
            now = datetime.now(timezone.utc)
            job = {
                "job_id": job_id,
                "status": "CREATED",
                "current_step": 1,
                "steps": _make_steps(),
                "created_at": now.isoformat(),
                "updated_at": now.isoformat(),
                "repo_url": job_data.get("repo_url", ""),
                "branch": job_data.get("branch", ""),
                "feature_branch": None,
                "pr_url": None,
                "error_message": None,
                **{k: v for k, v in job_data.items() if k not in ("repo_url", "branch")},
            }
            self._save(job)
            logger.info(f"Job {job_id} created — {_jobs_dir()}/{job_id}.json")
            return job

    async def get_job(self, job_id: str) -> dict | None:
        async with self._lock:
            return self._load(job_id)

    async def update_job(self, job_id: str, **kwargs) -> dict:
        async with self._lock:
            job = self._load(job_id)
            if job is None:
                raise KeyError(f"Job {job_id} not found in {_jobs_dir()}")
            job.update(_serialise(kwargs))
            job["updated_at"] = datetime.now(timezone.utc).isoformat()
            self._save(job)
            return job

    async def update_step(self, job_id: str, step_number: int, **kwargs) -> dict:
        async with self._lock:
            job = self._load(job_id)
            if job is None:
                raise KeyError(f"Job {job_id} not found")
            for step in job["steps"]:
                if step["step_number"] == step_number:
                    step.update(_serialise(kwargs))
                    break
            job["updated_at"] = datetime.now(timezone.utc).isoformat()
            self._save(job)
            return job

    async def set_plan(self, job_id: str, plan: dict) -> None:
        async with self._lock:
            _write_json(_plan_path(job_id), _serialise(plan))

    async def get_plan(self, job_id: str) -> dict | None:
        async with self._lock:
            return _read_json(_plan_path(job_id))

    async def list_jobs(self) -> list[dict]:
        async with self._lock:
            jobs = []
            try:
                for fname in os.listdir(_jobs_dir()):
                    if fname.endswith(".json") and not fname.endswith(".plan.json"):
                        data = _read_json(os.path.join(_jobs_dir(), fname))
                        if data:
                            jobs.append(data)
            except OSError:
                pass
            return jobs

    async def delete_job(self, job_id: str) -> None:
        async with self._lock:
            for path in (_job_path(job_id), _plan_path(job_id)):
                try:
                    os.remove(path)
                except FileNotFoundError:
                    pass


# Global singleton
job_store = JobStore()

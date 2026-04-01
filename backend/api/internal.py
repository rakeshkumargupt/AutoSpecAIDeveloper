"""
Internal API endpoints — called by the worker process to update job state.

These endpoints are NOT meant to be exposed externally; they are used for
inter-container communication between the worker and the backend.
"""

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.services.job_store import job_store

logger = logging.getLogger(__name__)

router = APIRouter()


class StepUpdate(BaseModel):
    status: str  # "pending" | "running" | "success" | "failed"
    details: Optional[str] = None
    error: Optional[str] = None


class StatusUpdate(BaseModel):
    status: str
    current_step: Optional[int] = None
    step_number: Optional[int] = None
    step_status: Optional[str] = None  # "running" | "success" | "failed"
    step_details: Optional[str] = None
    error_message: Optional[str] = None
    feature_branch: Optional[str] = None
    pr_url: Optional[str] = None
    plan: Optional[Any] = None


class LogEntry(BaseModel):
    level: str
    message: str
    step: Optional[int] = None
    timestamp: Optional[str] = None


# ---------------------------------------------------------------------------
# POST /api/internal/jobs/{job_id}/status
# ---------------------------------------------------------------------------

@router.post("/internal/jobs/{job_id}/status")
async def update_job_status(job_id: str, body: StatusUpdate):
    """
    Update job status and optional step progress.
    Called by the worker container over the internal Docker network.
    """
    job = await job_store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    update_kwargs: dict[str, Any] = {"status": body.status}

    if body.current_step is not None:
        update_kwargs["current_step"] = body.current_step
    if body.error_message is not None:
        update_kwargs["error_message"] = body.error_message
    if body.feature_branch is not None:
        update_kwargs["feature_branch"] = body.feature_branch
    if body.pr_url is not None:
        update_kwargs["pr_url"] = body.pr_url

    await job_store.update_job(job_id, **update_kwargs)

    # Update step if provided
    if body.step_number is not None and body.step_status is not None:
        step_kwargs: dict[str, Any] = {"status": body.step_status}
        now = datetime.now(timezone.utc).isoformat()

        if body.step_status == "running":
            step_kwargs["started_at"] = now
        elif body.step_status in ("success", "failed"):
            step_kwargs["completed_at"] = now

        if body.step_details:
            step_kwargs["details"] = body.step_details

        await job_store.update_step(job_id, body.step_number, **step_kwargs)

    # Store plan separately if provided
    if body.plan is not None:
        await job_store.set_plan(job_id, body.plan)

    logger.info(f"[{job_id}] Status updated to {body.status} (step={body.step_number})")
    return {"job_id": job_id, "status": body.status}


# ---------------------------------------------------------------------------
# GET /api/internal/jobs/{job_id}/status
# ---------------------------------------------------------------------------

@router.get("/internal/jobs/{job_id}/status")
async def get_job_status(job_id: str):
    """
    Return the current job status.
    Called by the worker to poll for approval decisions.
    """
    job = await job_store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    return {
        "job_id": job_id,
        "status": job["status"],
        "updated_at": job.get("updated_at"),
        "task_description": job.get("task_description", ""),
    }


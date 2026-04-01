"""
Jobs API router — all job lifecycle endpoints including SSE log streaming.
"""

import asyncio
import json
import logging
import queue as sync_queue
import threading
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse

from backend.config import settings
from backend.models.job import ApprovalRequest, JobCreate, JobStatus, RefineRequest
from backend.services.job_store import job_store
from backend.services.mq_manager import MQManagerError, get_mq_manager

logger = logging.getLogger(__name__)

router = APIRouter()

# Terminal states — cannot transition out of these
_TERMINAL = {
    JobStatus.COMPLETED,
    JobStatus.FAILED,
    JobStatus.CANCELLED,
    JobStatus.REJECTED,
    JobStatus.TIMED_OUT,
    JobStatus.TEST_FAILED,
}


# ---------------------------------------------------------------------------
# POST /api/jobs
# ---------------------------------------------------------------------------

@router.post("/jobs", status_code=201)
async def create_job(body: JobCreate):
    """Submit a new automation job."""
    job_id = f"job_{uuid4()}"

    # Serialise JobCreate — convert special types to plain strings
    job_data = body.model_dump()
    job_data["repo_url"] = str(job_data["repo_url"])
    job_data["pat_token"] = body.pat_token.get_secret_value()

    await job_store.create_job(job_id, job_data)

    # Enqueue to IBM MQ — non-fatal if MQ is unavailable
    mq_payload = {**job_data, "job_id": job_id}
    try:
        mq = get_mq_manager()
        mq.put_job(mq_payload, job_id)
    except MQManagerError as exc:
        logger.warning(f"MQ unavailable, job {job_id} stored locally only: {exc}")
        raise HTTPException(status_code=503, detail="Message queue unavailable") from exc
    except Exception as exc:
        logger.warning(f"Unexpected MQ error for job {job_id}: {exc}")
        raise HTTPException(status_code=503, detail="Message queue unavailable") from exc

    return JSONResponse(
        status_code=201,
        content={"job_id": job_id, "status": "CREATED"},
    )


# ---------------------------------------------------------------------------
# GET /api/jobs/{job_id}
# ---------------------------------------------------------------------------

@router.get("/jobs/{job_id}")
async def get_job(job_id: str):
    """Return full job state."""
    job = await job_store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    return _serialise_job(job)


# ---------------------------------------------------------------------------
# GET /api/jobs/{job_id}/plan
# ---------------------------------------------------------------------------

@router.get("/jobs/{job_id}/plan")
async def get_plan(job_id: str):
    """Return the AI-generated execution plan for a job."""
    job = await job_store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    plan = await job_store.get_plan(job_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not yet available")

    return _serialise_dates(plan)


# ---------------------------------------------------------------------------
# POST /api/jobs/{job_id}/approve
# ---------------------------------------------------------------------------

@router.post("/jobs/{job_id}/approve")
async def approve_job(job_id: str, body: ApprovalRequest):
    """Approve or reject the AI plan for a job."""
    job = await job_store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    if job["status"] != JobStatus.WAITING_APPROVAL:
        raise HTTPException(
            status_code=409,
            detail=f"Job is not awaiting approval (current status: {job['status']})",
        )

    new_status = JobStatus.APPROVED if body.approved else JobStatus.REJECTED

    try:
        mq = get_mq_manager()
        mq.put_approval_response(job_id, body.approved, body.feedback or "")
    except Exception as exc:
        logger.warning(f"Could not send approval to MQ for job {job_id}: {exc}")

    await job_store.update_job(job_id, status=new_status)

    return {"job_id": job_id, "status": new_status}


# ---------------------------------------------------------------------------
# POST /api/jobs/{job_id}/refine
# ---------------------------------------------------------------------------

@router.post("/jobs/{job_id}/refine")
async def refine_job(job_id: str, body: RefineRequest):
    """
    Request a plan regeneration with additional instructions.
    Sets status to REFINING so the worker re-runs generate_plan with the
    appended instructions, then returns to WAITING_APPROVAL.
    """
    job = await job_store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    if job["status"] != JobStatus.WAITING_APPROVAL:
        raise HTTPException(
            status_code=409,
            detail=f"Job is not awaiting approval (current status: {job['status']})",
        )

    # Append extra instructions to the stored task description
    original = job.get("task_description", "")
    extra = body.additional_instructions.strip()
    combined = f"{original}\n\n## Additional Instructions\n{extra}" if extra else original

    await job_store.update_job(
        job_id,
        status=JobStatus.REFINING,
        task_description=combined,
    )

    logger.info(f"[{job_id}] Refine requested — regenerating plan")
    return {"job_id": job_id, "status": "REFINING"}


# ---------------------------------------------------------------------------
# POST /api/jobs/{job_id}/stop
# ---------------------------------------------------------------------------

@router.post("/jobs/{job_id}/stop")
async def stop_job(job_id: str):
    """Cancel a running job."""
    job = await job_store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    if JobStatus(job["status"]) in _TERMINAL:
        raise HTTPException(
            status_code=409,
            detail=f"Job is already in a terminal state ({job['status']})",
        )

    await job_store.update_job(job_id, status=JobStatus.CANCELLED)

    # Best-effort cancellation log to MQ
    try:
        mq = get_mq_manager()
        mq.publish_log(
            job_id,
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "level": "INFO",
                "message": f"Job {job_id} cancelled by user",
                "step": None,
            },
        )
    except Exception as exc:
        logger.warning(f"Could not publish cancellation log for job {job_id}: {exc}")

    return {"job_id": job_id, "status": "CANCELLED"}


# ---------------------------------------------------------------------------
# GET /api/jobs/{job_id}/logs  (SSE)
# ---------------------------------------------------------------------------

@router.get("/jobs/{job_id}/logs")
async def stream_logs(job_id: str):
    """Stream job logs as Server-Sent Events."""
    job = await job_store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    log_q: sync_queue.Queue = sync_queue.Queue()
    stop_event = threading.Event()

    def mq_thread():
        try:
            mq = get_mq_manager()

            def on_message(entry: dict):
                if stop_event.is_set():
                    raise StopIteration
                log_q.put(json.dumps(entry, default=str))

            mq.subscribe_to_logs(job_id, on_message, timeout_ms=500)
        except StopIteration:
            pass
        except Exception as exc:
            logger.warning(f"MQ log subscription ended for job {job_id}: {exc}")
        finally:
            log_q.put(None)  # sentinel

    t = threading.Thread(target=mq_thread, daemon=True)
    t.start()

    async def generate():
        heartbeat_ticks = 0
        try:
            while True:
                try:
                    msg = log_q.get_nowait()
                    if msg is None:
                        # MQ thread finished
                        break
                    yield f"event: log\ndata: {msg}\n\n"
                    heartbeat_ticks = 0
                except sync_queue.Empty:
                    heartbeat_ticks += 1
                    if heartbeat_ticks >= 300:  # 300 × 50 ms = 15 s
                        yield f"event: heartbeat\ndata: {{}}\n\n"
                        heartbeat_ticks = 0
                await asyncio.sleep(0.05)
        except asyncio.CancelledError:
            pass
        finally:
            stop_event.set()

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _serialise_dates(obj):
    """Recursively convert datetime objects to ISO strings for JSON."""
    if isinstance(obj, dict):
        return {k: _serialise_dates(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_serialise_dates(i) for i in obj]
    if isinstance(obj, datetime):
        return obj.isoformat()
    return obj


def _serialise_job(job: dict) -> dict:
    return _serialise_dates(job)

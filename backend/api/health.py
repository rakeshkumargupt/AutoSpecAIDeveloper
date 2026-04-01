"""
Health check router.
"""

import logging
import time
from datetime import datetime, timezone

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from backend.config import settings
from backend.services.mq_manager import get_mq_manager

logger = logging.getLogger(__name__)

router = APIRouter()

_start_time = time.time()


@router.get("/health")
async def health_check():
    """Check service health including IBM MQ connectivity."""
    uptime = int(time.time() - _start_time)

    mq_status = "disconnected"
    overall = "degraded"

    try:
        mq = get_mq_manager()
        result = mq.health_check()
        if result.get("connected"):
            mq_status = "connected"
            overall = "ok"
    except Exception as e:
        logger.warning(f"MQ health check failed: {e}")

    status_code = 200 if overall == "ok" else 503

    return JSONResponse(
        status_code=status_code,
        content={
            "status": overall,
            "ibm_mq": mq_status,
            "queue_manager": settings.ibm_mq_queue_manager,
            "version": "0.1.0",
            "uptime_seconds": uptime,
        },
    )

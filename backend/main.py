"""
ARAP Backend API - Main application entry point.

This FastAPI application provides REST endpoints for the AI Repo Automation Platform,
handling job submission, status tracking, log streaming, and approval workflows.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings

logger = logging.getLogger(__name__)

# Version constant
API_VERSION = "0.1.0"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan — startup and shutdown."""
    # Startup
    print(f"🚀 Starting ARAP Backend API v{API_VERSION}")
    print(f"📡 IBM MQ: {settings.ibm_mq_host}:{settings.ibm_mq_port}")
    print(f"🔒 CORS Origins: {settings.cors_origins}")
    print(f"⚙️  Max Concurrent Jobs: {settings.max_concurrent_jobs}")
    print(f"⏱️  Job Timeout: {settings.job_timeout_minutes} minutes")

    # Initialise job store (already a module-level singleton, just log it)
    from backend.services.job_store import job_store, _jobs_dir  # noqa: F401
    d = _jobs_dir()
    import os; os.makedirs(d, exist_ok=True)
    logger.info(f"Job store initialised — path: {d}")

    # Warm up MQ manager (best-effort)
    try:
        from backend.services.mq_manager import get_mq_manager
        get_mq_manager()
        logger.info("MQ manager initialised")
    except Exception as exc:
        logger.warning(f"MQ manager init failed (continuing without MQ): {exc}")

    yield

    # Shutdown
    print("🛑 Shutting down ARAP Backend API")


def create_app() -> FastAPI:
    """
    Application factory for creating FastAPI instance.
    
    Returns:
        FastAPI: Configured FastAPI application
    """
    app = FastAPI(
        title="ARAP Backend API",
        description=(
            "AI Repo Automation Platform - Backend API for automating repository code changes. "
            "Provides endpoints for job submission, status tracking, log streaming, and approval workflows."
        ),
        version=API_VERSION,
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    # Configure CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    from backend.api import jobs, health, internal
    app.include_router(jobs.router, prefix="/api", tags=["jobs"])
    app.include_router(health.router, prefix="/api", tags=["health"])
    app.include_router(internal.router, prefix="/api", tags=["internal"])

    return app


# Create application instance
app = create_app()


@app.get("/", tags=["Root"])
async def root():
    """
    Root endpoint with API information.
    
    Provides links to documentation and key endpoints.
    
    Returns:
        dict: API metadata and navigation links
    """
    return {
        "message": "ARAP Backend API",
        "version": API_VERSION,
        "description": "AI Repo Automation Platform - Automate repository code changes with AI",
        "docs": "/api/docs",
        "redoc": "/api/redoc",
        "health": "/api/health",
        "endpoints": {
            "jobs": "/api/jobs",
            "health": "/api/health",
        },
    }

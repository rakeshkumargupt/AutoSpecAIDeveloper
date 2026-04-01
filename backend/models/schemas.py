"""
Consolidated Pydantic schemas for the AI Repo Automation Platform.

This module re-exports all data models from job.py for convenient importing.
All models use Pydantic v2 with comprehensive validation rules.
"""

from backend.models.job import (
    ApprovalRequest,
    EditPair,
    JobCreate,
    JobResponse,
    JobStatus,
    LogEntry,
    Plan,
    PlanStep,
    RepoAnalysis,
    StepInfo,
)

__all__ = [
    # Enums
    "JobStatus",
    # Request Models
    "JobCreate",
    "ApprovalRequest",
    # Response Models
    "JobResponse",
    "StepInfo",
    "Plan",
    "PlanStep",
    "EditPair",
    "RepoAnalysis",
    "LogEntry",
]

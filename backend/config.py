"""
Application configuration using Pydantic v2 settings.

All configuration is loaded from environment variables with sensible defaults.
Supports .env file loading for local development.
"""

from typing import Union

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings with Pydantic v2 validation.
    
    All settings can be overridden via environment variables.
    For example, IBM_MQ_HOST=your-mq-host will override the default.
    """

    # Server Configuration
    host: str = Field(default="0.0.0.0", description="Server host")
    port: int = Field(default=8000, ge=1, le=65535, description="Server port")
    debug: bool = Field(default=False, description="Debug mode")

    # CORS Configuration
    cors_origins: Union[str, list[str]] = Field(
        default=["http://localhost:3000"],
        description="Allowed CORS origins (comma-separated string or list)",
    )

    # IBM MQ Configuration
    ibm_mq_host: str = Field(default="localhost", description="IBM MQ host")
    ibm_mq_port: int = Field(default=1414, ge=1, le=65535, description="IBM MQ port")
    ibm_mq_queue_manager: str = Field(default="QM1", description="Queue manager name")
    ibm_mq_channel: str = Field(default="DEV.APP.SVRCONN", description="MQ channel")
    ibm_mq_job_queue: str = Field(default="DEV.QUEUE.1", description="Job queue name")
    ibm_mq_user: str = Field(default="app", description="MQ username (optional)")
    ibm_mq_password: str = Field(default="passw0rd", description="MQ password (optional)")

    # OpenAI-compatible API Configuration — any OpenAI-compatible provider
    # (OpenRouter, Nvidia NIM, Azure OpenAI, etc.)
    openai_api_key: str = Field(default="", description="API key for the OpenAI-compatible provider")
    openai_model: str = Field(
        default="minimax/minimax-m2.5:free",
        description="Model name (e.g. minimax/minimax-m2.5:free, qwen/qwen3-coder-480b-a35b-instruct)",
    )
    openai_api_base: str = Field(
        default="https://openrouter.ai/api/v1",
        description="Base URL for the OpenAI-compatible API endpoint",
    )
    openai_reasoning_enabled: bool = Field(
        default=True,
        description="Pass extra_body reasoning.enabled=True (OpenRouter extended thinking models)",
    )

    # Agent Configuration
    agent_max_iterations: int = Field(
        default=200, ge=1, le=500,
        description="Maximum iterations for the agentic tool-calling loop",
    )

    # Job Configuration
    job_timeout_minutes: int = Field(
        default=300, ge=1, le=1200, description="Job timeout in minutes"
    )
    approval_timeout_minutes: int = Field(
        default=300, ge=1, le=600, description="Approval timeout in minutes"
    )
    max_concurrent_jobs: int = Field(
        default=100, ge=1, le=1000, description="Maximum concurrent jobs"
    )

    # Docker Configuration
    docker_base_url: str = Field(
        default="unix://var/run/docker.sock", description="Docker daemon URL"
    )
    docker_image: str = Field(
        default="python:3.11-slim", description="Default Docker image for jobs"
    )
    docker_memory_limit: str = Field(
        default="2g", description="Docker container memory limit"
    )
    docker_cpu_limit: float = Field(
        default=2.0, ge=0.1, le=160.0, description="Docker container CPU limit"
    )

    # Internal API URL (used by the worker container to call the backend)
    backend_internal_url: str = Field(
        default="http://backend:8000",
        description="Internal URL of the backend service (worker → backend HTTP calls)",
    )

    # Storage Configuration
    workspace_dir: str = Field(
        default="/tmp/arap-workspaces", description="Base directory for job workspaces"
    )

    # Logging Configuration
    log_level: str = Field(
        default="INFO",
        description="Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v) -> list[str]:
        """Parse CORS origins from string or list."""
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return list(v)

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level is one of the standard levels."""
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        v_upper = v.upper()
        if v_upper not in valid_levels:
            raise ValueError(f"Log level must be one of {valid_levels}")
        return v_upper


# Global settings instance
settings = Settings()

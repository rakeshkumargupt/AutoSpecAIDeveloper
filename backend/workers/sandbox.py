"""
Docker sandbox manager for ARAP worker.
Manages isolated containers for job execution.
"""
import os
import shutil
from datetime import datetime, timezone

import docker
from docker.errors import NotFound

_WORKSPACE_BASE = "/tmp/arap"


def create_workspace(job_id: str) -> str:
    """Create /tmp/arap/{job_id} directory, return path."""
    path = os.path.join(_WORKSPACE_BASE, job_id)
    os.makedirs(path, exist_ok=True)
    return path


def cleanup_workspace(job_id: str) -> None:
    """Remove /tmp/arap/{job_id} directory."""
    path = os.path.join(_WORKSPACE_BASE, job_id)
    if os.path.exists(path):
        shutil.rmtree(path, ignore_errors=True)


def exec_in_container(container, command: str, cwd: str = "/workspace") -> tuple[int, str, str]:
    """Run command in container via docker exec, return (exit_code, stdout, stderr)."""
    result = container.exec_run(
        cmd=["sh", "-c", command],
        workdir=cwd,
        demux=True,
    )
    exit_code = result.exit_code
    stdout_bytes, stderr_bytes = result.output if result.output else (b"", b"")
    stdout = (stdout_bytes or b"").decode("utf-8", errors="replace")
    stderr = (stderr_bytes or b"").decode("utf-8", errors="replace")
    return exit_code, stdout, stderr


class SandboxManager:
    def __init__(self):
        self.client = docker.from_env()

    def _resolve_image(self) -> str:
        """Use arap-sandbox:latest if available, otherwise python:3.11-slim."""
        try:
            self.client.images.get("arap-sandbox:latest")
            return "arap-sandbox:latest"
        except docker.errors.ImageNotFound:
            return "python:3.11-slim"

    def create_container(self, job_id: str, workspace_dir: str) -> object:
        """
        Create Docker container with resource limits and workspace volume.
        """
        image = self._resolve_image()
        container_name = f"arap-{job_id[:8]}"

        return self.client.containers.create(
            image=image,
            name=container_name,
            mem_limit="512m",
            cpu_quota=50000,  # 50% of 1 CPU
            volumes={workspace_dir: {"bind": "/workspace", "mode": "rw"}},
            working_dir="/workspace",
            command="sleep infinity",
            detach=True,
        )

    def start_container(self, container) -> None:
        """Start container."""
        container.start()

    def stop_and_remove(self, job_id: str) -> None:
        """Stop and remove container arap-{job_id[:8]}, ignore NotFound."""
        container_name = f"arap-{job_id[:8]}"
        try:
            container = self.client.containers.get(container_name)
            container.stop(timeout=10)
            container.remove(force=True)
        except NotFound:
            pass
        except Exception:
            pass

    def cleanup_orphaned(self, max_age_hours: int = 2) -> None:
        """Remove arap-* containers older than max_age_hours."""
        now = datetime.now(timezone.utc)
        try:
            containers = self.client.containers.list(
                all=True, filters={"name": "arap-"}
            )
        except Exception:
            return

        for container in containers:
            if not container.name.startswith("arap-"):
                continue
            try:
                created_str = container.attrs.get("Created", "")
                # Docker timestamps look like: 2024-01-15T10:30:00.123456789Z
                # Truncate nanoseconds to microseconds
                ts = created_str[:26].rstrip('Z')
                created_at = datetime.fromisoformat(ts).replace(tzinfo=timezone.utc)
                age_hours = (now - created_at).total_seconds() / 3600
                if age_hours > max_age_hours:
                    container.stop(timeout=5)
                    container.remove(force=True)
            except Exception:
                pass

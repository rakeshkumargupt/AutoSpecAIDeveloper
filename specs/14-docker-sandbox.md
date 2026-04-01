# 14 — Docker Sandbox Spec

> Each job executes in an isolated Docker container for security and reproducibility.

---

## Container Lifecycle

```
Job Enqueued
    │
    ▼
docker create (image, mounts, limits)
    │
    ▼
docker start
    │
    ▼
Worker orchestrates steps inside container
    │
    ▼
Job completes / fails / cancelled
    │
    ▼
docker stop (10s grace) → docker rm → cleanup workspace
```

---

## Container Configuration

### Base Image
```dockerfile
# Dockerfile.sandbox
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    patch \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install common tools for test execution
RUN pip install --no-cache-dir pytest

WORKDIR /workspace
```

### Container Create Options

```python
import docker

def create_sandbox(job_id: str) -> docker.models.containers.Container:
    client = docker.from_env()

    container = client.containers.create(
        image="arap-sandbox:latest",
        name=f"arap-{job_id[:8]}",
        working_dir="/workspace",
        environment={
            "JOB_ID": job_id,
            "PYTHONDONTWRITEBYTECODE": "1",
        },
        mem_limit="512m",           # 512 MB RAM
        cpu_period=100000,
        cpu_quota=50000,            # 50% of 1 CPU
        network_mode="bridge",       # Internet access for git clone
        volumes={
            f"/tmp/arap/{job_id}": {
                "bind": "/workspace",
                "mode": "rw",
            }
        },
        auto_remove=False,           # We handle cleanup manually
        detach=True,
    )
    return container
```

---

## Resource Limits

| Resource     | Limit        | Reason                        |
|--------------|--------------|-------------------------------|
| Memory       | 512 MB       | Prevent OOM from test suites  |
| CPU          | 0.5 cores    | Fair scheduling               |
| Disk         | 2 GB         | Max workspace size            |
| Network      | Unrestricted | Needed for git clone + push   |
| PID limit    | 256          | Prevent fork bombs            |
| Timeout      | 60 min       | Max job duration              |

---

## Execution Model

Two approaches (choose based on complexity):

### Option A: Worker Executes Commands via Docker Exec (MVP)

Worker runs on host, uses `docker exec` to run commands inside container:

```python
def exec_in_sandbox(container, command: str, timeout: int = 300) -> tuple[int, str]:
    exec_result = container.exec_run(
        cmd=["bash", "-c", command],
        workdir="/workspace",
        demux=True,                  # Separate stdout/stderr
    )
    stdout = exec_result.output[0].decode() if exec_result.output[0] else ""
    stderr = exec_result.output[1].decode() if exec_result.output[1] else ""
    return exec_result.exit_code, stdout + stderr
```

### Option B: Worker Runs Inside Container (Advanced)

Worker code copied into container, executes as main process. More complex but better isolation.

**MVP → Use Option A.**

---

## Cleanup

```python
def cleanup_sandbox(job_id: str):
    client = docker.from_env()

    # Stop container
    try:
        container = client.containers.get(f"arap-{job_id[:8]}")
        container.stop(timeout=10)
        container.remove(force=True)
    except docker.errors.NotFound:
        pass

    # Remove workspace files
    workspace_path = f"/tmp/arap/{job_id}"
    if os.path.exists(workspace_path):
        shutil.rmtree(workspace_path, ignore_errors=True)
```

### Cleanup Triggers
- Job reaches terminal state (COMPLETED, FAILED, CANCELLED, etc.)
- Container exceeds timeout (60 min)
- Background cleanup cron: remove orphaned containers older than 2 hours

---

## Container Naming

| Format                    | Example                |
|---------------------------|------------------------|
| `arap-{job_id[:8]}`      | `arap-a1b2c3d4`        |

---

## Security Considerations

| Concern                  | Mitigation                                  |
|--------------------------|---------------------------------------------|
| Container escape         | Non-root user, read-only rootfs (future)    |
| Network abuse            | Rate limit outbound, restrict to Azure URLs |
| Disk fill                | 2GB workspace limit                         |
| Long-running jobs        | 60 min hard timeout                         |
| Leftover containers      | Background cleanup cron                     |
| PAT exposure             | Env var only, never written to disk         |

---

## Docker Compose Service

```yaml
# For building the sandbox image
sandbox:
  build:
    context: .
    dockerfile: Dockerfile.sandbox
  image: arap-sandbox:latest
  profiles:
    - build-only   # Not run as a service
```

## Acceptance Criteria

- [ ] Containers created with correct resource limits
- [ ] Git operations work inside container
- [ ] Test execution works inside container
- [ ] Containers cleaned up after job completion
- [ ] Containers cleaned up after job failure/cancel
- [ ] Orphaned containers removed by background cron
- [ ] PAT never written to container filesystem
- [ ] Container named consistently for identification


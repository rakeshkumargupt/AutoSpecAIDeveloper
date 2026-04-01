# 17 — Config & Environment Variables

> All configuration via environment variables. `.env` file for local dev.

---

## Environment Variables

### Backend (FastAPI)

| Variable                     | Required | Default                        | Description                        |
|------------------------------|----------|--------------------------------|------------------------------------|
| `IBM_MQ_QUEUE_MANAGER`      | Yes      | `EKYCINDSIT.QM`               | MQ Queue Manager name              |
| `IBM_MQ_CHANNEL`            | Yes      | `EKYCINDSIT.SVRCONN`          | MQ Server Connection channel       |
| `IBM_MQ_CONN_NAME`          | Yes      | `<your-mq-host>(<your-mq-port>)`           | MQ connection string (host:port)   |
| `IBM_MQ_HOST`               | Yes      | `<your-mq-host>`                  | MQ broker host                     |
| `IBM_MQ_PORT`               | Yes      | `<your-mq-port>`                        | MQ broker port                     |
| `IBM_MQ_QUEUE_NAME`         | Yes      | `EKYCINDSIT.IN`               | Job dispatch queue name            |
| `AZURE_OPENAI_ENDPOINT`     | Yes      | —                              | Azure OpenAI endpoint URL          |
| `AZURE_OPENAI_KEY`          | Yes      | —                              | Azure OpenAI API key               |
| `AZURE_OPENAI_DEPLOYMENT`   | Yes      | —                              | Model deployment name              |
| `AZURE_OPENAI_API_VERSION`  | No       | `2024-10-21`                   | API version                        |
| `CORS_ORIGINS`               | No       | `http://localhost:3000`        | Comma-separated origins            |
| `LOG_LEVEL`                  | No       | `INFO`                         | Logging level                      |
| `MAX_JOB_DURATION_MINUTES`  | No       | `60`                           | Job timeout                        |
| `APPROVAL_TIMEOUT_MINUTES`  | No       | `30`                           | Approval wait timeout              |
| `WORKSPACE_BASE_DIR`        | No       | `/tmp/arap`                    | Base dir for job workspaces        |
| `MAX_REPO_SIZE_MB`          | No       | `500`                          | Max repo size to clone             |

### Frontend (Next.js)

| Variable                     | Required | Default                    | Description              |
|------------------------------|----------|----------------------------|--------------------------|
| `NEXT_PUBLIC_API_URL`        | Yes      | `http://localhost:8000`    | Backend API base URL     |

### Worker

Uses same variables as Backend (shares the Python environment).

---

## .env.example

```env
# ============================================
# ARAP — Environment Configuration
# ============================================

# --- IBM MQ ---
IBM_MQ_QUEUE_MANAGER=EKYCINDSIT.QM
IBM_MQ_CHANNEL=EKYCINDSIT.SVRCONN
IBM_MQ_CONN_NAME=<your-mq-host>(<your-mq-port>)
IBM_MQ_HOST=<your-mq-host>
IBM_MQ_PORT=<your-mq-port>
IBM_MQ_QUEUE_NAME=EKYCINDSIT.IN

# --- Azure OpenAI ---
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_KEY=your-api-key-here
AZURE_OPENAI_DEPLOYMENT=gpt-4o
AZURE_OPENAI_API_VERSION=2024-10-21

# --- Backend ---
CORS_ORIGINS=http://localhost:3000
LOG_LEVEL=INFO
MAX_JOB_DURATION_MINUTES=60
APPROVAL_TIMEOUT_MINUTES=30
WORKSPACE_BASE_DIR=/tmp/arap
MAX_REPO_SIZE_MB=500

# --- Frontend ---
NEXT_PUBLIC_API_URL=http://localhost:8000
```

---

## Config Class (Backend)

```python
# app/config.py
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # IBM MQ
    ibm_mq_queue_manager: str = "EKYCINDSIT.QM"
    ibm_mq_channel: str = "EKYCINDSIT.SVRCONN"
    ibm_mq_conn_name: str = "<your-mq-host>(<your-mq-port>)"
    ibm_mq_host: str = "<your-mq-host>"
    ibm_mq_port: int = <your-mq-port>
    ibm_mq_queue_name: str = "EKYCINDSIT.IN"

    # Azure OpenAI
    azure_openai_endpoint: str
    azure_openai_key: str
    azure_openai_deployment: str
    azure_openai_api_version: str = "2024-10-21"

    # App
    cors_origins: str = "http://localhost:3000"
    log_level: str = "INFO"
    max_job_duration_minutes: int = 60
    approval_timeout_minutes: int = 30
    workspace_base_dir: str = "/tmp/arap"
    max_repo_size_mb: int = 500

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

settings = Settings()
```

---

## Docker Compose Environment

```yaml
services:
  backend:
    environment:
      - IBM_MQ_QUEUE_MANAGER=EKYCINDSIT.QM
      - IBM_MQ_CHANNEL=EKYCINDSIT.SVRCONN
      - IBM_MQ_CONN_NAME=<your-mq-host>(<your-mq-port>)
      - IBM_MQ_HOST=<your-mq-host>
      - IBM_MQ_PORT=<your-mq-port>
      - IBM_MQ_QUEUE_NAME=EKYCINDSIT.IN
    env_file:
      - .env

  worker:
    environment:
      - IBM_MQ_QUEUE_MANAGER=EKYCINDSIT.QM
      - IBM_MQ_CHANNEL=EKYCINDSIT.SVRCONN
      - IBM_MQ_CONN_NAME=<your-mq-host>(<your-mq-port>)
      - IBM_MQ_HOST=<your-mq-host>
      - IBM_MQ_PORT=<your-mq-port>
      - IBM_MQ_QUEUE_NAME=EKYCINDSIT.IN
    env_file:
      - .env

  frontend:
    environment:
      - NEXT_PUBLIC_API_URL=http://backend:8000
```

---

## Acceptance Criteria

- [ ] All required variables validated on startup (fail fast if missing)
- [ ] `.env.example` provided with all variables documented
- [ ] Settings class loads from `.env` file and environment
- [ ] Docker Compose passes correct IBM MQ connection details
- [ ] No secrets hardcoded in source code
- [ ] Frontend only accesses `NEXT_PUBLIC_` prefixed vars


# Design Document: AI Repo Automation Platform (ARAP)

## Overview

A web-based system that automates repository code changes through AI-powered planning and deterministic execution. Users submit a task description and repository URL, the system generates an execution plan, gets approval, applies changes, runs tests, and creates a Pull Request—all with live terminal visibility.

## System Architecture

### High-Level Components

```
Frontend (Next.js) ←→ Backend API (FastAPI) ←→ IBM MQ ←→ Worker (Python) ←→ Docker Sandbox
                                                                    ↓
                                                            Azure DevOps (Git + API)
```

### Component Details

**Frontend (Next.js 14+)**
- Landing page with input form (8 fields)
- Dashboard with split-screen layout (timeline + terminal)
- SSE client for real-time log streaming
- xterm.js terminal rendering
- Plan viewer with approve/reject UI

**Backend API (FastAPI)**
- REST endpoints for job CRUD operations
- SSE endpoint for log streaming
- Job validation and state management
- IBM MQ producer (job queue) and consumer (log topics)
- In-memory/SQLite job state store

**IBM MQ Integration**
- Queue Manager: `EKYCINDSIT.QM` at `10.121.3.78:62005`
- Job Queue: `EKYCINDSIT.IN` (job dispatch)
- Log Topic: `ARAP/LOGS/<job_id>` (real-time streaming)
- State Topic: `ARAP/STATE/<job_id>` (step transitions)
- Approval Queue: `ARAP.APPROVAL.<job_id>` (blocking approval flow)

**Worker (Python)**
- Consumes jobs from IBM MQ queue
- Orchestrates 10-step execution pipeline
- Spawns Docker containers for isolation
- Publishes logs and state updates to IBM MQ topics
- Integrates with Azure OpenAI for plan generation

**Docker Sandbox**
- Per-job isolated container
- Git operations (clone, branch, commit, push)
- Test execution
- Automatic cleanup on completion/failure

## Data Models

### Core Models

**JobCreate** (Input)
- user_name, email, repo_url, branch
- task_description (10-5000 chars)
- test_mode: NEW | EXISTING | SKIP
- commit_message
- pat_token (Azure DevOps PAT)

**JobStatus** (Enum)
- CREATED, CLONING, BRANCH_SETUP, REPO_ANALYSIS
- PLAN_GENERATED, WAITING_APPROVAL, APPROVED
- CODE_MODIFICATION, TEST_EXECUTION, COMMIT_PUSH
- PR_CREATED, COMPLETED
- FAILED, CANCELLED, REJECTED, TIMED_OUT, TEST_FAILED

**Plan** (AI-Generated)
- summary: High-level description
- steps: Array of PlanStep (file operations)
- estimated_files_changed, languages_detected
- risk_level: low | medium | high

**PlanStep** (File Operation)
- file_path, action (CREATE | MODIFY | DELETE)
- description, reasoning
- content (for CREATE) or diff (for MODIFY)

## API Contracts

### Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| POST | /api/jobs | Create new job |
| GET | /api/jobs/{id} | Get job status |
| GET | /api/jobs/{id}/logs | Stream logs (SSE) |
| GET | /api/jobs/{id}/plan | Get generated plan |
| POST | /api/jobs/{id}/approve | Approve/reject plan |
| POST | /api/jobs/{id}/stop | Stop execution |
| GET | /api/health | Health check |

### SSE Events

- `log`: Log line from worker
- `step_change`: Step status transition
- `job_complete`: Job finished
- `heartbeat`: Keep-alive (every 15s)

## Worker Execution Pipeline

### 10-Step Process

1. **Cloning Repository** - `git clone --depth 1 --single-branch`
2. **Branch Setup** - Checkout base + create `feature/arap-<job_id>`
3. **Repository Analysis** - Detect language, build tool, test framework
4. **Plan Generation** - AI generates structured execution plan
5. **Awaiting Approval** - Block until user approves/rejects
6. **Applying Changes** - Execute plan steps deterministically
7. **Running Tests** - Based on test_mode selection
8. **Committing & Pushing** - `git add . && git commit && git push`
9. **Creating PR** - Azure DevOps REST API
10. **Completed** - Summary with PR link

### Repository Detection

| Marker File | Language | Test Command |
|-------------|----------|--------------|
| pom.xml | Java | mvn test |
| build.gradle | Java | gradle test |
| package.json | Node.js | npm test |
| requirements.txt | Python | pytest |
| pyproject.toml | Python | pytest |
| go.mod | Go | go test ./... |

## Security Considerations

- PAT tokens encrypted at rest
- Never log sensitive credentials
- Docker containers have limited network access
- Workspace cleanup after job completion
- Input validation on all endpoints

## Technology Stack

**Frontend**: Next.js 14+, Tailwind CSS, shadcn/ui, xterm.js, React Hook Form + Zod

**Backend**: FastAPI, Pydantic v2, Uvicorn, pymqi (IBM MQ client)

**Execution**: Docker, Docker SDK for Python, Git CLI

**AI**: Azure OpenAI (GPT-4o/4.1) with structured outputs

**Infrastructure**: Docker Compose for local dev, IBM MQ (external)

## Deployment Architecture

```yaml
services:
  frontend:
    ports: ["3000:3000"]
    depends_on: [backend]
  
  backend:
    ports: ["8000:8000"]
    environment:
      - IBM_MQ_HOST=10.121.3.78
      - IBM_MQ_PORT=62005
  
  worker:
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
    environment:
      - IBM_MQ_HOST=10.121.3.78
```

## Error Handling Strategy

- Exponential backoff for Azure DevOps API rate limits
- Retry logic for transient failures (3 attempts)
- Graceful degradation when tests fail
- Container cleanup on any failure
- Detailed error messages in logs and UI

## Testing Strategy

**Unit Tests**: Individual functions and utilities
**Integration Tests**: API endpoints, IBM MQ interactions
**E2E Tests**: Full job lifecycle with mock repositories
**Property-Based Tests**: Input validation, state transitions

## Performance Targets

- Job creation: < 500ms
- Log streaming latency: < 100ms
- Approval gate response: < 1s
- Container stop: < 10s
- SSE heartbeat: 15s interval

## Acceptance Criteria

- [ ] User can submit job via landing page
- [ ] Dashboard shows real-time progress with 10 steps
- [ ] Live terminal streams logs with < 100ms latency
- [ ] AI generates reviewable execution plan
- [ ] User can approve/reject plan
- [ ] Code changes applied deterministically
- [ ] Tests execute based on selected mode
- [ ] PR created in Azure DevOps with correct metadata
- [ ] User can stop execution at any time
- [ ] All services start with `docker compose up`

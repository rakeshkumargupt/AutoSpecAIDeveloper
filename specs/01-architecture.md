# 01 — System Architecture

## High-Level Diagram

```
┌──────────────────┐         ┌──────────────────┐
│                  │  HTTP    │                  │
│   Next.js 14+    │────────▶│   FastAPI         │
│   (Frontend)     │◀────────│   (Backend API)   │
│   Port: 3000     │   SSE   │   Port: 8000      │
│                  │         │                  │
└──────────────────┘         └────────┬─────────┘
                                      │
                              ┌───────▼────────┐
                              │                │
                              │  IBM MQ        │
                              │  <your-mq-host>   │
                              │  Port: 62005   │
                              │  (Queue+Topic) │
                              │                │
                              └───────┬────────┘
                                      │
                              ┌───────▼────────┐
                              │                │
                              │  MQ Worker(s)  │
                              │  (Python)      │
                              │                │
                              └───────┬────────┘
                                      │
                              ┌───────▼────────┐      ┌──────────────┐
                              │                │      │              │
                              │  Docker        │─────▶│ Azure DevOps │
                              │  Sandbox       │      │ (Git + API)  │
                              │  (per job)     │      │              │
                              └────────────────┘      └──────────────┘
```

## Component Responsibilities

### Frontend (Next.js 14+)
- **Runtime:** Node.js 20+
- **Responsibilities:**
  - Landing page with input form
  - Dashboard with split-screen layout
  - SSE client for live log streaming
  - xterm.js terminal rendering
  - Plan viewer with approve/reject UI
- **Communicates with:** Backend API only (no direct MQ access)

### Backend API (FastAPI)
- **Runtime:** Python 3.11+
- **Responsibilities:**
  - REST API for job CRUD
  - SSE endpoint for log streaming
  - Job validation and creation
  - IBM MQ producer (enqueue jobs to `EKYCINDSIT.IN`)
  - IBM MQ topic subscriber (relay logs to SSE)
  - In-memory / SQLite job state store
- **Communicates with:** IBM MQ, Frontend (via SSE)

### IBM MQ
- **Queue Manager:** `EKYCINDSIT.QM`
- **Channel:** `EKYCINDSIT.SVRCONN`
- **Host:** `<your-mq-host>`
- **Port:** `62005`
- **Job Queue:** `EKYCINDSIT.IN`
- **Roles:**
  1. **Job Queue** — `EKYCINDSIT.IN` queue for job dispatch to workers
  2. **Log Streaming** — Topic `ARAP/LOGS/<job_id>` for real-time log pub/sub
  3. **Approval Gate** — Reply queue `ARAP.APPROVAL.<job_id>` for blocking approval flow
  4. **State Updates** — Topic `ARAP/STATE/<job_id>` for step transition events

### Worker (MQ Consumer)
- **Runtime:** Python 3.11+ (same as backend)
- **Responsibilities:**
  - Consume jobs from `EKYCINDSIT.IN` queue
  - Orchestrate the 9-step execution pipeline
  - Spawn Docker containers for sandboxed execution
  - Publish logs to IBM MQ topic `ARAP/LOGS/<job_id>`
  - Update job state via IBM MQ topic `ARAP/STATE/<job_id>`
- **Communicates with:** IBM MQ, Docker daemon, Azure DevOps API

### Docker Sandbox
- **Base Image:** `python:3.11-slim` (or language-specific)
- **Responsibilities:**
  - Isolated filesystem for git clone
  - Run tests safely
  - Network access only to Azure DevOps (optional: restrict)
- **Lifecycle:** Created per job, destroyed after completion/failure

## Data Flow

```
1. User submits form → POST /api/jobs → Backend validates → stores job state in-memory/SQLite
2. Backend puts job message → IBM MQ queue EKYCINDSIT.IN → Worker consumes message
3. Worker starts pipeline → publishes logs to MQ topic ARAP/LOGS/<job_id>
4. Frontend connects SSE → Backend subscribes MQ topic → streams to client
5. Worker reaches approval gate → sets state WAITING_APPROVAL → waits on ARAP.APPROVAL.<job_id> queue
6. User approves → POST /api/jobs/<id>/approve → Backend puts approval msg to ARAP.APPROVAL.<job_id>
7. Worker receives approval → continues pipeline → commits → creates PR
8. Worker publishes COMPLETED to ARAP/STATE/<job_id> → done
```

## Network Topology (Docker Compose)

| Service    | Port  | Network       | Notes                    |
|------------|-------|---------------|--------------------------|
| frontend   | 3000  | arap-network  | Exposed to host          |
| backend    | 8000  | arap-network  | Exposed to host          |
| ibm-mq     | 62005 | arap-network  | External: <your-mq-host>    |
| worker     | —     | arap-network  | No exposed port          |

## Technology Justification

| Choice       | Why                                                    | Alternatives Considered     |
|--------------|--------------------------------------------------------|-----------------------------|
| Next.js      | SSR + App Router + ecosystem maturity                  | Vite+React, SvelteKit       |
| FastAPI      | Async Python, Pydantic, SSE support, already in project| Django, Flask, Express      |
| IBM MQ       | Enterprise-grade queue, existing infra, topic pub/sub  | Redis, RabbitMQ, Kafka      |
| pymqi        | Mature Python IBM MQ client library                    | JMS (Java-only)             |
| Docker       | Isolation, reproducibility, cleanup                    | Direct subprocess (unsafe)  |
| Azure OpenAI | Enterprise-grade, structured outputs                   | OpenAI direct, Anthropic    |

## Acceptance Criteria

- [ ] All services start with `docker compose up` (backend, worker, frontend connect to external IBM MQ)
- [ ] Frontend can reach backend API
- [ ] Backend can put a job message to IBM MQ queue `EKYCINDSIT.IN`
- [ ] Worker can consume and process a job from the queue
- [ ] Logs flow from worker → IBM MQ topic → backend SSE → frontend
- [ ] Docker sandbox containers are created and cleaned up per job


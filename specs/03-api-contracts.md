# 03 — API Contracts

> All endpoints are served by FastAPI at `http://localhost:8000`. CORS allows `http://localhost:3000`.

---

## Base Configuration

```
Base URL:    /api
Content-Type: application/json (except SSE)
Auth:        None (MVP — single user, PAT per job)
```

---

## POST /api/jobs — Create Job

**Purpose:** Validate input, store job, enqueue to worker.

**Request:**
```json
{
  "user_name": "Rakesh Gupta",
  "email": "rakesh@example.com",
  "repo_url": "https://dev.azure.com/org/project/_git/repo",
  "branch": "main",
  "task_description": "Add input validation to all API endpoints",
  "test_mode": "EXISTING",
  "commit_message": "feat: add input validation to API endpoints",
  "pat_token": "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
}
```

**Response (201):**
```json
{
  "job_id": "job_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "status": "CREATED"
}
```

**Errors:**
| Code | Condition                        |
|------|----------------------------------|
| 400  | Validation error (missing/invalid fields) |
| 422  | Pydantic validation failure      |
| 503  | IBM MQ unavailable             |

---

## GET /api/jobs/{job_id} — Get Job Status

**Purpose:** Return current job state with all step details.

**Response (200):**
```json
{
  "job_id": "job_a1b2c3d4-...",
  "status": "CODE_MODIFICATION",
  "current_step": 6,
  "steps": [
    {
      "step_number": 1,
      "label": "Cloning Repository",
      "status": "success",
      "started_at": "2026-03-25T10:00:00Z",
      "completed_at": "2026-03-25T10:00:12Z",
      "duration_seconds": 12.3,
      "details": "Cloned 245 files (3.2 MB)",
      "error": null
    }
  ],
  "created_at": "2026-03-25T10:00:00Z",
  "updated_at": "2026-03-25T10:05:30Z",
  "repo_url": "https://dev.azure.com/...",
  "branch": "main",
  "feature_branch": "feature/arap-a1b2c3d4",
  "pr_url": null,
  "error_message": null
}
```

**Errors:**
| Code | Condition       |
|------|-----------------|
| 404  | Job not found   |

**Polling:** Frontend polls every 2 seconds (fallback if SSE disconnects).

---

## GET /api/jobs/{job_id}/logs — Stream Logs (SSE)

**Purpose:** Real-time log streaming from worker to frontend.

**Headers:**
```
Accept: text/event-stream
Cache-Control: no-cache
Connection: keep-alive
```

**Event Format:**
```
event: log
data: {"timestamp":"2026-03-25T10:00:05Z","level":"INFO","message":"Cloning repository...","step":1}

event: log
data: {"timestamp":"2026-03-25T10:00:06Z","level":"STDOUT","message":"remote: Enumerating objects: 245","step":1}

event: step_change
data: {"step":2,"status":"running"}

event: job_complete
data: {"status":"COMPLETED","pr_url":"https://dev.azure.com/..."}

event: heartbeat
data: {}
```

**Event Types:**
| Event          | Purpose                              | Frequency     |
|----------------|--------------------------------------|---------------|
| `log`          | Log line from worker                 | As produced   |
| `step_change`  | Step status transition               | Per transition|
| `job_complete` | Job finished (success/fail/cancel)   | Once          |
| `heartbeat`    | Keep connection alive                | Every 15s     |

**Errors:**
| Code | Condition       |
|------|-----------------|
| 404  | Job not found   |

---

## GET /api/jobs/{job_id}/plan — Get Generated Plan

**Purpose:** Retrieve the AI-generated execution plan for review.

**Response (200):**
```json
{
  "job_id": "job_a1b2c3d4-...",
  "summary": "Add Pydantic validation models to 3 API endpoint files",
  "steps": [
    {
      "step_id": 1,
      "file_path": "src/api/users.py",
      "action": "MODIFY",
      "description": "Add UserCreate Pydantic model and validate request body",
      "content": null,
      "diff": "--- a/src/api/users.py\n+++ b/src/api/users.py\n@@ ...",
      "reasoning": "This endpoint accepts raw dict — adding Pydantic model ensures type safety"
    },
    {
      "step_id": 2,
      "file_path": "src/models/validation.py",
      "action": "CREATE",
      "description": "Create shared validation models module",
      "content": "from pydantic import BaseModel...",
      "diff": null,
      "reasoning": "Centralize validation models for reuse"
    }
  ],
  "estimated_files_changed": 3,
  "languages_detected": ["python"],
  "risk_level": "low",
  "generated_at": "2026-03-25T10:01:00Z"
}
```

**Errors:**
| Code | Condition                                 |
|------|-------------------------------------------|
| 404  | Job not found or plan not yet generated   |
| 409  | Job not in WAITING_APPROVAL state         |

---

## POST /api/jobs/{job_id}/approve — Approve or Reject Plan

**Purpose:** User decision gate. Unblocks the worker.

**Request:**
```json
{
  "approved": true,
  "feedback": null
}
```

or rejection:
```json
{
  "approved": false,
  "feedback": "The plan modifies files outside the target module"
}
```

**Response (200):**
```json
{
  "job_id": "job_a1b2c3d4-...",
  "status": "APPROVED"
}
```

**Errors:**
| Code | Condition                              |
|------|----------------------------------------|
| 404  | Job not found                          |
| 409  | Job not in WAITING_APPROVAL state      |

---

## POST /api/jobs/{job_id}/stop — Stop Execution

**Purpose:** Cancel a running job. Kills Docker container.

**Response (200):**
```json
{
  "job_id": "job_a1b2c3d4-...",
  "status": "CANCELLED"
}
```

**Errors:**
| Code | Condition                              |
|------|----------------------------------------|
| 404  | Job not found                          |
| 409  | Job already completed/cancelled        |

**Side Effects:**
1. Sets job status → `CANCELLED`
2. Sends `docker stop` to sandbox container
3. Publishes cancellation event to log stream
4. Cleans up workspace files

---

## GET /api/health — Health Check

**Response (200):**
```json
{
  "status": "ok",
  "ibm_mq": "connected",
  "queue_manager": "EKYCINDSIT.QM",
  "workers": 2,
  "version": "0.1.0",
  "uptime_seconds": 3600
}
```

**Response (503):**
```json
{
  "status": "degraded",
  "ibm_mq": "disconnected",
  "queue_manager": "EKYCINDSIT.QM",
  "workers": 0,
  "version": "0.1.0",
  "uptime_seconds": 3600
}
```

---

## CORS Configuration

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
```

---

## Acceptance Criteria

- [ ] All endpoints return correct status codes
- [ ] SSE stream delivers logs within 100ms of worker emission
- [ ] Approval endpoint unblocks worker within 1 second
- [ ] Stop endpoint kills container within 10 seconds
- [ ] Health endpoint reflects actual IBM MQ/worker state
- [ ] CORS headers present for frontend origin


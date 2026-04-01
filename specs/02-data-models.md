# 02 — Data Models

> All backend models use **Pydantic v2**. All frontend types use **TypeScript interfaces**.

---

## Backend Models (Python / Pydantic)

### JobCreate — Request Body for POST /api/jobs

```python
class JobCreate(BaseModel):
    user_name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    repo_url: HttpUrl                          # Azure DevOps Git URL
    branch: str = Field(..., min_length=1, max_length=200)
    task_description: str = Field(..., min_length=10, max_length=5000)
    test_mode: Literal["NEW", "EXISTING", "SKIP"]
    commit_message: str = Field(..., min_length=1, max_length=500)
    pat_token: SecretStr                       # Azure DevOps PAT
```

### JobStatus — Enum of all possible states

```python
class JobStatus(str, Enum):
    CREATED          = "CREATED"
    CLONING          = "CLONING"
    BRANCH_SETUP     = "BRANCH_SETUP"
    REPO_ANALYSIS    = "REPO_ANALYSIS"
    PLAN_GENERATED   = "PLAN_GENERATED"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    APPROVED         = "APPROVED"
    CODE_MODIFICATION = "CODE_MODIFICATION"
    TEST_EXECUTION   = "TEST_EXECUTION"
    COMMIT_PUSH      = "COMMIT_PUSH"
    PR_CREATED       = "PR_CREATED"
    COMPLETED        = "COMPLETED"
    FAILED           = "FAILED"
    CANCELLED        = "CANCELLED"
    REJECTED         = "REJECTED"
    TIMED_OUT        = "TIMED_OUT"
    TEST_FAILED      = "TEST_FAILED"
```

### StepInfo — Individual step status

```python
class StepInfo(BaseModel):
    step_number: int                           # 1-10
    label: str                                 # e.g. "Cloning Repository"
    status: Literal["pending", "running", "success", "failed", "skipped"]
    started_at: datetime | None = None
    completed_at: datetime | None = None
    duration_seconds: float | None = None
    details: str | None = None                 # Expandable detail text
    error: str | None = None                   # Error message if failed
```

### JobResponse — GET /api/jobs/{id} response

```python
class JobResponse(BaseModel):
    job_id: str                                # "job_<uuid>"
    status: JobStatus
    current_step: int                          # 1-10
    steps: list[StepInfo]                      # 10 steps
    created_at: datetime
    updated_at: datetime
    repo_url: str
    branch: str
    feature_branch: str | None                 # "feature/arap-<job_id>"
    pr_url: str | None                         # Azure DevOps PR link
    error_message: str | None
```

### PlanStep — Single file operation in the plan

```python
class PlanStep(BaseModel):
    step_id: int                               # Sequential
    file_path: str                             # Relative to repo root
    action: Literal["CREATE", "MODIFY", "DELETE"]
    description: str                           # Human-readable explanation
    content: str | None = None                 # Full content for CREATE
    diff: str | None = None                    # Unified diff for MODIFY
    reasoning: str | None = None               # AI's reasoning
```

### Plan — Full execution plan

```python
class Plan(BaseModel):
    job_id: str
    summary: str                               # High-level summary
    steps: list[PlanStep]
    estimated_files_changed: int
    languages_detected: list[str]
    risk_level: Literal["low", "medium", "high"]
    generated_at: datetime
```

### ApprovalRequest — POST /api/jobs/{id}/approve body

```python
class ApprovalRequest(BaseModel):
    approved: bool
    feedback: str | None = None                # Optional rejection reason
```

### RepoAnalysis — Output of repository analysis

```python
class RepoAnalysis(BaseModel):
    primary_language: str                      # "python", "java", "nodejs", etc.
    build_tool: str | None                     # "maven", "gradle", "npm", etc.
    test_framework: str | None                 # "pytest", "jest", "junit", etc.
    test_command: str | None                   # "pytest", "npm test", etc.
    file_count: int
    total_size_bytes: int
    key_files: list[str]                       # Important files for AI context
    directory_tree: str                        # Truncated tree string
    detected_markers: dict[str, bool]          # e.g. {"pom.xml": True, ...}
```

### LogEntry — Single log message

```python
class LogEntry(BaseModel):
    timestamp: datetime
    level: Literal["INFO", "WARN", "ERROR", "DEBUG", "STDOUT", "STDERR"]
    message: str
    step: int | None = None                    # Which step produced this
```

---

## Frontend Types (TypeScript)

```typescript
// types.ts

export type JobStatus =
  | "CREATED" | "CLONING" | "BRANCH_SETUP" | "REPO_ANALYSIS"
  | "PLAN_GENERATED" | "WAITING_APPROVAL" | "APPROVED"
  | "CODE_MODIFICATION" | "TEST_EXECUTION" | "COMMIT_PUSH"
  | "PR_CREATED" | "COMPLETED"
  | "FAILED" | "CANCELLED" | "REJECTED" | "TIMED_OUT" | "TEST_FAILED";

export type TestMode = "NEW" | "EXISTING" | "SKIP";

export interface JobCreateRequest {
  user_name: string;
  email: string;
  repo_url: string;
  branch: string;
  task_description: string;
  test_mode: TestMode;
  commit_message: string;
  pat_token: string;
}

export interface StepInfo {
  step_number: number;
  label: string;
  status: "pending" | "running" | "success" | "failed" | "skipped";
  started_at: string | null;
  completed_at: string | null;
  duration_seconds: number | null;
  details: string | null;
  error: string | null;
}

export interface JobResponse {
  job_id: string;
  status: JobStatus;
  current_step: number;
  steps: StepInfo[];
  created_at: string;
  updated_at: string;
  repo_url: string;
  branch: string;
  feature_branch: string | null;
  pr_url: string | null;
  error_message: string | null;
}

export interface PlanStep {
  step_id: number;
  file_path: string;
  action: "CREATE" | "MODIFY" | "DELETE";
  description: string;
  content: string | null;
  diff: string | null;
  reasoning: string | null;
}

export interface Plan {
  job_id: string;
  summary: string;
  steps: PlanStep[];
  estimated_files_changed: number;
  languages_detected: string[];
  risk_level: "low" | "medium" | "high";
  generated_at: string;
}

export interface LogEntry {
  timestamp: string;
  level: "INFO" | "WARN" | "ERROR" | "DEBUG" | "STDOUT" | "STDERR";
  message: string;
  step: number | null;
}
```

---

## IBM MQ Queue & Topic Schema

### Connection Details

| Property           | Value                       |
|--------------------|-----------------------------|
| Queue Manager      | `EKYCINDSIT.QM`             |
| Channel            | `EKYCINDSIT.SVRCONN`        |
| Host               | `<your-mq-host>`               |
| Port               | `62005`                     |
| Job Queue          | `EKYCINDSIT.IN`             |

### Queue & Topic Naming

| Name Pattern                          | Type      | Purpose                          | Message TTL |
|---------------------------------------|-----------|----------------------------------|-------------|
| `EKYCINDSIT.IN`                       | Queue     | Job dispatch (backend → worker)  | 24h         |
| `ARAP/LOGS/<job_id>`                  | Topic     | Real-time log streaming          | —           |
| `ARAP/STATE/<job_id>`                 | Topic     | Step transition events           | —           |
| `ARAP.APPROVAL.<job_id>`              | Dyn Queue | Approval gate (backend → worker) | 30m         |
| `ARAP.PLAN.<job_id>`                  | Dyn Queue | Plan delivery (worker → backend) | 30m         |

### Job State Store (In-Memory / SQLite)

Since IBM MQ is a message broker (not a key-value store), job state is maintained in-process:

| Store Key              | Type   | Purpose                          | TTL      |
|------------------------|--------|----------------------------------|----------|
| `jobs[<id>]`           | Dict   | Job state & metadata             | 24h      |
| `jobs[<id>].steps`     | List   | Step info entries                | 24h      |
| `jobs[<id>].plan`      | Dict   | Serialized Plan JSON             | 24h      |
| `jobs[<id>].container` | String | Docker container ID              | 24h      |

### MQ Message Formats

**Job Message (put to `EKYCINDSIT.IN`):**
```json
{
  "job_id": "job_<uuid>",
  "user_name": "...",
  "email": "...",
  "repo_url": "...",
  "branch": "...",
  "task_description": "...",
  "test_mode": "EXISTING",
  "commit_message": "...",
  "pat_token": "..."
}
```

**Log Message (published to `ARAP/LOGS/<job_id>`):**
```json
{
  "timestamp": "2026-03-25T10:00:05Z",
  "level": "INFO",
  "message": "Cloning repository...",
  "step": 1
}
```

**Approval Message (put to `ARAP.APPROVAL.<job_id>`):**
```json
{
  "approved": true,
  "feedback": null
}
```

---

## Acceptance Criteria

- [ ] All Pydantic models validate correctly with sample data
- [ ] TypeScript types match Pydantic models 1:1
- [ ] IBM MQ queue/topic naming documented and consistent across services
- [ ] Enum values identical between Python and TypeScript


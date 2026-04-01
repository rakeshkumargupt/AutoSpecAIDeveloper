# 19 — Testing Strategy Spec

> Unit, integration, and E2E test plan for the ARAP platform.

---

## Test Pyramid

```
         ╱  E2E Tests  ╲          ← 5 tests  (Playwright)
        ╱  Integration   ╲        ← 15 tests (API + IBM MQ)
       ╱   Unit Tests     ╲       ← 40 tests (pytest + jest)
      ╱────────────────────╲
```

---

## Backend Unit Tests (pytest)

### Test Files

| File                          | Tests | What It Covers                    |
|-------------------------------|-------|-----------------------------------|
| `tests/test_models.py`       | 8     | Pydantic model validation         |
| `tests/test_git_service.py`  | 6     | URL parsing, branch naming, redaction |
| `tests/test_repo_analysis.py`| 6     | Language detection, tree generation |
| `tests/test_plan_validation.py` | 5  | Path traversal, file existence    |
| `tests/test_code_modification.py` | 5 | CREATE/MODIFY/DELETE operations   |
| `tests/test_state_machine.py`| 6     | Valid/invalid state transitions   |
| `tests/test_security.py`     | 4     | Input sanitization, redaction     |

### Key Test Cases

```python
# test_models.py
def test_job_create_valid():
    """Valid JobCreate model accepts correct data."""

def test_job_create_invalid_email():
    """JobCreate rejects invalid email."""

def test_job_create_invalid_url():
    """JobCreate rejects non-Azure DevOps URL."""

# test_git_service.py
def test_parse_azure_devops_url():
    """Parses standard Azure DevOps URL correctly."""

def test_parse_visualstudio_url():
    """Parses legacy visualstudio.com URL."""

def test_redact_pat_from_url():
    """PAT is replaced with *** in URLs."""

def test_branch_name_generation():
    """Feature branch follows naming convention."""

# test_repo_analysis.py
def test_detect_python_project():
    """Detects Python via requirements.txt."""

def test_detect_nodejs_project():
    """Detects Node.js via package.json."""

def test_detect_java_maven_project():
    """Detects Java/Maven via pom.xml."""

def test_unknown_project():
    """Returns 'unknown' when no markers found."""

# test_state_machine.py
def test_valid_transition():
    """CREATED → CLONING is valid."""

def test_invalid_transition():
    """CREATED → COMPLETED raises error."""

def test_terminal_state_no_transition():
    """FAILED cannot transition to anything."""

def test_cancel_from_any_active_state():
    """CANCELLED reachable from all non-terminal states."""

# test_security.py
def test_path_traversal_blocked():
    """../../../etc/passwd is rejected."""

def test_safe_path_accepted():
    """src/main.py within workspace is accepted."""

def test_commit_message_sanitized():
    """Shell metacharacters removed from commit message."""
```

---

## Backend Integration Tests

### Prerequisites
- IBM MQ reachable (use external SIT instance or local dev MQ container)
- No Azure OpenAI needed (mock AI responses)

| File                           | Tests | What It Covers                   |
|--------------------------------|-------|----------------------------------|
| `tests/test_api_jobs.py`      | 5     | Job CRUD endpoints               |
| `tests/test_api_approval.py`  | 3     | Approve/reject flow              |
| `tests/test_api_health.py`    | 2     | Health check                     |
| `tests/test_mq_pubsub.py`     | 3     | MQ log publishing and subscribing |
| `tests/test_worker_pipeline.py`| 2    | Worker executes mocked pipeline  |

### Key Test Cases

```python
# test_api_jobs.py
async def test_create_job_success(client):
    """POST /api/jobs returns 201 with job_id."""

async def test_create_job_invalid_email(client):
    """POST /api/jobs returns 400 for bad email."""

async def test_get_job_status(client):
    """GET /api/jobs/{id} returns correct state."""

async def test_get_job_not_found(client):
    """GET /api/jobs/nonexistent returns 404."""

# test_api_approval.py
async def test_approve_plan(client):
    """POST /api/jobs/{id}/approve with approved=true unblocks worker."""

async def test_reject_plan(client):
    """POST /api/jobs/{id}/approve with approved=false sets REJECTED."""

async def test_approve_wrong_state(client):
    """POST /api/jobs/{id}/approve in non-WAITING state returns 409."""
```

---

## Frontend Unit Tests (Jest + React Testing Library)

| File                                  | Tests | What It Covers               |
|---------------------------------------|-------|------------------------------|
| `__tests__/landing-form.test.tsx`    | 5     | Form validation, submit      |
| `__tests__/execution-timeline.test.tsx`| 4   | Step rendering, status icons |
| `__tests__/plan-viewer.test.tsx`     | 3     | Plan display, approve/reject |
| `__tests__/terminal-panel.test.tsx`  | 3     | Log rendering                |

---

## E2E Tests (Playwright)

| Test                          | What It Covers                              |
|-------------------------------|---------------------------------------------|
| `e2e/happy-path.spec.ts`    | Full flow: submit → dashboard → complete     |
| `e2e/form-validation.spec.ts`| All validation errors shown correctly        |
| `e2e/cancel-job.spec.ts`    | Submit then cancel mid-execution             |
| `e2e/reject-plan.spec.ts`   | Submit then reject the plan                  |
| `e2e/sse-reconnect.spec.ts` | SSE disconnects and reconnects               |

### E2E Environment
- Full Docker Compose stack running
- Mock Azure DevOps (local git server)
- Mock Azure OpenAI (fixed responses)

---

## Test Configuration

### pytest.ini
```ini
[pytest]
testpaths = tests
asyncio_mode = auto
markers =
    unit: Unit tests (no external deps)
    integration: Integration tests (IBM MQ required)
    slow: Tests that take > 5s
```

### Running Tests

```bash
# Backend — all tests
cd backend && pytest

# Backend — unit only
cd backend && pytest -m unit

# Backend — integration only
cd backend && pytest -m integration

# Frontend — unit tests
cd frontend && npm test

# E2E
cd frontend && npx playwright test
```

---

## CI Pipeline (GitHub Actions / Azure DevOps)

```yaml
stages:
  - name: lint
    commands:
      - cd backend && ruff check .
      - cd frontend && npm run lint

  - name: unit-tests
    commands:
      - cd backend && pytest -m unit
      - cd frontend && npm test

  - name: integration-tests
    services: [ibm-mq]  # IBM MQ dev container or external SIT instance
    commands:
      - cd backend && pytest -m integration

  - name: build
    commands:
      - docker compose build

  - name: e2e-tests
    commands:
      - docker compose up -d
      - cd frontend && npx playwright test
      - docker compose down
```

---

## Coverage Targets

| Component      | Target  | Tool              |
|----------------|---------|-------------------|
| Backend        | ≥ 80%   | pytest-cov        |
| Frontend       | ≥ 70%   | jest --coverage   |
| E2E            | N/A     | Playwright        |

---

## Acceptance Criteria

- [ ] 40+ backend unit tests passing
- [ ] 15+ backend integration tests passing
- [ ] 15+ frontend unit tests passing
- [ ] 5 E2E tests covering core flows
- [ ] Backend coverage ≥ 80%
- [ ] All tests run in CI pipeline
- [ ] No test depends on external services (mocked)


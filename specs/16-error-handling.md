# 16 — Error Handling Spec

> Taxonomy of errors, recovery strategies, and user-facing messages.

---

## Error Categories

### Category 1: Validation Errors (User Fixable)

| Error                    | When             | User Message                          | HTTP |
|--------------------------|------------------|---------------------------------------|------|
| Invalid email            | Job creation     | "Please enter a valid email address"  | 400  |
| Invalid repo URL         | Job creation     | "URL must be a valid Azure DevOps repo URL" | 400 |
| Empty task description   | Job creation     | "Task description must be at least 10 characters" | 400 |
| Invalid branch name      | Job creation     | "Branch name contains invalid characters" | 400 |

### Category 2: Infrastructure Errors (System)

| Error                    | When             | Recovery                              | User Message                 |
|--------------------------|------------------|---------------------------------------|------------------------------|
| IBM MQ unavailable       | Any time         | Retry 3x, then fail                  | "Service temporarily unavailable" |
| Docker daemon down       | Job start        | Fail immediately                      | "Execution environment unavailable" |
| Worker crash             | Mid-execution    | MQ message re-delivery once           | "Job interrupted, retrying..." |
| Disk full                | Clone/modify     | Fail                                  | "Insufficient storage"       |

### Category 3: Git Errors (External)

| Error                    | When             | Recovery                              | User Message                 |
|--------------------------|------------------|---------------------------------------|------------------------------|
| Auth failure (401)       | Clone/push       | Fail immediately                      | "Authentication failed — check your PAT" |
| Repo not found (404)     | Clone            | Fail immediately                      | "Repository not found — check URL" |
| Branch not found         | Checkout         | Fail immediately                      | "Branch '{name}' not found"  |
| Network timeout          | Clone/push       | Retry 1x                             | "Network timeout — retrying" |
| Push rejected            | Push             | Fail                                  | "Push rejected by remote"    |

### Category 4: AI Errors

| Error                    | When             | Recovery                              | User Message                 |
|--------------------------|------------------|---------------------------------------|------------------------------|
| API rate limit (429)     | Plan generation  | Retry 3x with backoff                | "AI service busy, retrying..." |
| API timeout              | Plan generation  | Retry 2x                             | "Plan generation timed out"  |
| Invalid JSON response    | Plan generation  | Re-prompt 2x                         | "Retrying plan generation..."  |
| Plan validation failed   | Plan generation  | Re-prompt 1x with errors             | "Plan validation failed"     |

### Category 5: Execution Errors

| Error                    | When             | Recovery                              | User Message                 |
|--------------------------|------------------|---------------------------------------|------------------------------|
| File not found           | Code modification| Fail step, fail job                   | "File not found: {path}"    |
| Path traversal           | Code modification| Fail immediately                      | "Invalid file path detected" |
| Test failure             | Test execution   | Fail with TEST_FAILED                 | "Tests failed — see output"  |
| Test timeout             | Test execution   | Kill process, fail                    | "Tests timed out after {X}m" |
| PR creation failed       | PR creation      | Retry 1x                             | "Failed to create PR — {reason}" |

---

## Error Response Format

### API Error Response
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please enter a valid email address",
    "field": "email",
    "details": null
  }
}
```

### Job Error (in JobResponse)
```json
{
  "job_id": "job_...",
  "status": "FAILED",
  "error_message": "Authentication failed — check your PAT token",
  "steps": [
    {
      "step_number": 1,
      "label": "Cloning Repository",
      "status": "failed",
      "error": "git clone failed: Authentication failed for 'https://dev.azure.com/...'"
    }
  ]
}
```

---

## Retry Logic

```python
import time

def with_retry(fn, max_retries: int = 3, base_delay: float = 2.0):
    for attempt in range(max_retries + 1):
        try:
            return fn()
        except RetryableError as e:
            if attempt == max_retries:
                raise
            delay = base_delay * (2 ** attempt)  # Exponential backoff
            time.sleep(delay)
```

### Retryable vs Non-Retryable

| Retryable                 | Non-Retryable              |
|---------------------------|----------------------------|
| Network timeout           | Auth failure (401)         |
| IBM MQ connection error   | Repo not found (404)       |
| AI API rate limit (429)   | Path traversal             |
| AI API timeout            | Validation error           |
| Docker exec timeout       | Plan rejected by user      |

---

## Frontend Error Display

| Error Type      | Display                                |
|-----------------|----------------------------------------|
| Validation      | Inline field errors (red text)         |
| API failure     | Toast notification (red)               |
| Job failure     | Step card shows red ❌ with message    |
| SSE disconnect  | Banner: "Connection lost — reconnecting..." |
| Terminal error  | Red text in terminal output            |

---

## Acceptance Criteria

- [ ] All error categories handled with appropriate recovery
- [ ] User-facing messages are clear and actionable
- [ ] PAT-related errors never expose the token
- [ ] Retryable errors use exponential backoff
- [ ] Non-retryable errors fail fast
- [ ] Error state persisted in job for post-mortem
- [ ] Frontend shows errors in appropriate UI elements


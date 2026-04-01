# 04 — Job State Machine

> Every job follows a strict linear state machine with failure/cancel branches.

---

## State Diagram

```
                         ┌──────────┐
                         │ CREATED  │
                         └────┬─────┘
                              │ enqueue
                         ┌────▼─────┐
                    ┌────│ CLONING  │────┐
                    │    └────┬─────┘    │ fail
                    │         │          ▼
                    │    ┌────▼───────┐ ┌────────┐
                    │    │BRANCH_SETUP│ │ FAILED │
                    │    └────┬───────┘ └────────┘
                    │         │ fail ──────▶ ↑
                    │    ┌────▼────────┐
                    │    │REPO_ANALYSIS│
                    │    └────┬────────┘
                    │         │ fail ──────▶ FAILED
                    │    ┌────▼──────────┐
                    │    │PLAN_GENERATED │
                    │    └────┬──────────┘
                    │         │
                    │    ┌────▼───────────┐
             cancel │    │WAITING_APPROVAL│──reject──▶ REJECTED
                    │    └────┬───────────┘
                    │         │ approve
                    │    ┌────▼─────┐
                    │    │ APPROVED │
                    │    └────┬─────┘
                    │         │
                    │    ┌────▼───────────────┐
                    │    │CODE_MODIFICATION   │
                    │    └────┬───────────────┘
                    │         │ fail ──────▶ FAILED
                    │    ┌────▼──────────┐
                    │    │TEST_EXECUTION │──fail──▶ TEST_FAILED
                    │    └────┬──────────┘
                    │         │
                    │    ┌────▼───────┐
                    │    │COMMIT_PUSH │
                    │    └────┬───────┘
                    │         │ fail ──────▶ FAILED
                    │    ┌────▼────────┐
                    │    │ PR_CREATED  │
                    │    └────┬────────┘
                    │         │
                    │    ┌────▼──────┐
                    └───▶│COMPLETED  │
                         └──────────┘

        At any active state:
        user cancel ──▶ CANCELLED
        timeout     ──▶ TIMED_OUT
```

## State Definitions

| State               | Description                                  | Terminal? |
|---------------------|----------------------------------------------|-----------|
| `CREATED`           | Job accepted, queued for processing          | No        |
| `CLONING`           | Git clone in progress                        | No        |
| `BRANCH_SETUP`      | Creating feature branch                      | No        |
| `REPO_ANALYSIS`     | Analyzing repo structure & language          | No        |
| `PLAN_GENERATED`    | AI plan ready for review                     | No        |
| `WAITING_APPROVAL`  | Blocked — waiting for user decision          | No        |
| `APPROVED`          | User approved — execution resuming           | No        |
| `CODE_MODIFICATION` | Applying file changes per plan               | No        |
| `TEST_EXECUTION`    | Running tests                                | No        |
| `COMMIT_PUSH`       | Git add, commit, push                        | No        |
| `PR_CREATED`        | Pull request created                         | No        |
| `COMPLETED`         | All done — PR link available                 | ✅ Yes    |
| `FAILED`            | Unrecoverable error at any step              | ✅ Yes    |
| `CANCELLED`         | User stopped execution                       | ✅ Yes    |
| `REJECTED`          | User rejected the plan                       | ✅ Yes    |
| `TIMED_OUT`         | Approval or execution timeout exceeded       | ✅ Yes    |
| `TEST_FAILED`       | Tests did not pass                           | ✅ Yes    |

## Transition Rules

```python
VALID_TRANSITIONS = {
    "CREATED":           ["CLONING", "CANCELLED"],
    "CLONING":           ["BRANCH_SETUP", "FAILED", "CANCELLED"],
    "BRANCH_SETUP":      ["REPO_ANALYSIS", "FAILED", "CANCELLED"],
    "REPO_ANALYSIS":     ["PLAN_GENERATED", "FAILED", "CANCELLED"],
    "PLAN_GENERATED":    ["WAITING_APPROVAL", "CANCELLED"],
    "WAITING_APPROVAL":  ["APPROVED", "REJECTED", "CANCELLED", "TIMED_OUT"],
    "APPROVED":          ["CODE_MODIFICATION", "CANCELLED"],
    "CODE_MODIFICATION": ["TEST_EXECUTION", "FAILED", "CANCELLED"],
    "TEST_EXECUTION":    ["COMMIT_PUSH", "TEST_FAILED", "CANCELLED"],
    "COMMIT_PUSH":       ["PR_CREATED", "FAILED", "CANCELLED"],
    "PR_CREATED":        ["COMPLETED", "FAILED", "CANCELLED"],
    # Terminal states — no transitions out
    "COMPLETED":         [],
    "FAILED":            [],
    "CANCELLED":         [],
    "REJECTED":          [],
    "TIMED_OUT":         [],
    "TEST_FAILED":       [],
}
```

## Step-to-State Mapping

| Step # | Label                 | State During         | State On Success     |
|--------|-----------------------|----------------------|----------------------|
| 1      | Cloning Repository    | `CLONING`            | → `BRANCH_SETUP`     |
| 2      | Checking Out Branch   | `BRANCH_SETUP`       | → `REPO_ANALYSIS`    |
| 3      | Exploring Repository  | `REPO_ANALYSIS`      | → `PLAN_GENERATED`   |
| 4      | Generating Plan       | `PLAN_GENERATED`     | → `WAITING_APPROVAL` |
| 5      | Awaiting Approval     | `WAITING_APPROVAL`   | → `APPROVED`         |
| 6      | Applying Changes      | `CODE_MODIFICATION`  | → `TEST_EXECUTION`   |
| 7      | Running Tests         | `TEST_EXECUTION`     | → `COMMIT_PUSH`      |
| 8      | Committing & Pushing  | `COMMIT_PUSH`        | → `PR_CREATED`       |
| 9      | Creating PR           | `PR_CREATED`         | → `COMPLETED`        |
| 10     | Completed             | `COMPLETED`          | (terminal)           |

## Timeouts

| Timeout              | Default  | Configurable | Resulting State |
|----------------------|----------|--------------|-----------------|
| Approval wait        | 30 min   | Yes          | `TIMED_OUT`     |
| Clone operation      | 5 min    | Yes          | `FAILED`        |
| Test execution       | 10 min   | Yes          | `FAILED`        |
| Total job duration   | 60 min   | Yes          | `TIMED_OUT`     |

## Acceptance Criteria

- [ ] State transitions validated — invalid transitions raise errors
- [ ] Every state change publishes event to IBM MQ topic `ARAP/STATE/<job_id>`
- [ ] Terminal states cannot be transitioned out of
- [ ] Timeouts trigger correct terminal state
- [ ] Cancel is accepted from any non-terminal state


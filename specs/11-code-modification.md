# 11 — Code Modification Spec

> Step 6 of the pipeline. Applies file changes from the approved plan.

---

## Purpose

Execute each `PlanStep` deterministically — create, modify, or delete files exactly as the plan specifies.

## Execution Engine

```python
def apply_plan(workspace_dir: str, plan: Plan, publish_log) -> None:
    for step in plan.steps:
        file_path = os.path.join(workspace_dir, step.file_path)
        publish_log("INFO", f"[{step.step_id}/{len(plan.steps)}] {step.action} {step.file_path}")

        if step.action == "CREATE":
            create_file(file_path, step.content)
        elif step.action == "MODIFY":
            modify_file(file_path, step.diff)
        elif step.action == "DELETE":
            delete_file(file_path)

        publish_log("INFO", f"  ✅ {step.action} complete: {step.file_path}")
```

---

## CREATE Operation

```python
def create_file(file_path: str, content: str) -> None:
    # Ensure parent directories exist
    os.makedirs(os.path.dirname(file_path), exist_ok=True)

    # Safety: refuse to overwrite existing file
    if os.path.exists(file_path):
        raise FileExistsError(f"Cannot CREATE: {file_path} already exists")

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content)
```

## MODIFY Operation

Two strategies (try unified diff first, fall back to full replacement):

```python
import subprocess

def modify_file(file_path: str, diff: str) -> None:
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Cannot MODIFY: {file_path} not found")

    # Strategy 1: Apply unified diff with `patch`
    try:
        result = subprocess.run(
            ["patch", file_path],
            input=diff,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            return
    except Exception:
        pass

    # Strategy 2: If diff contains full replacement content marker
    # The AI may provide full file content as fallback
    if diff.startswith("FULL_REPLACE:"):
        content = diff[len("FULL_REPLACE:"):]
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        return

    raise RuntimeError(f"Failed to apply diff to {file_path}")
```

## DELETE Operation

```python
def delete_file(file_path: str) -> None:
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Cannot DELETE: {file_path} not found")

    os.remove(file_path)

    # Clean up empty parent directories
    parent = os.path.dirname(file_path)
    while parent and not os.listdir(parent):
        os.rmdir(parent)
        parent = os.path.dirname(parent)
```

---

## Safety Checks (Pre-execution)

Before applying any step:

| Check                          | Action if Failed                    |
|--------------------------------|-------------------------------------|
| Path traversal detection       | FAIL immediately                    |
| File exists (for MODIFY/DELETE)| FAIL with clear error               |
| File not exists (for CREATE)   | FAIL with clear error               |
| File is binary                 | SKIP with warning                   |
| File size > 1MB                | WARN but proceed                    |
| Workspace boundary             | FAIL — never write outside workspace|

### Path Traversal Guard

```python
def is_safe_path(workspace_dir: str, file_path: str) -> bool:
    resolved = os.path.realpath(os.path.join(workspace_dir, file_path))
    return resolved.startswith(os.path.realpath(workspace_dir))
```

---

## Rollback Strategy

If any step fails mid-execution:

1. Log which steps succeeded and which failed
2. Set job status → `FAILED`
3. **Do NOT rollback** — leave files as-is for debugging
4. Include partial change list in error details
5. The feature branch was never pushed, so no harm done

---

## Logging

For each step:
```
[INFO] [1/3] CREATE src/models/validation.py
[INFO]   ✅ CREATE complete: src/models/validation.py
[INFO] [2/3] MODIFY src/api/users.py
[INFO]   Applying unified diff (23 lines changed)
[INFO]   ✅ MODIFY complete: src/api/users.py
[INFO] [3/3] DELETE src/old_validator.py
[INFO]   ✅ DELETE complete: src/old_validator.py
[INFO] All 3 plan steps applied successfully
```

## Acceptance Criteria

- [ ] CREATE writes file with correct content and creates parent dirs
- [ ] MODIFY applies unified diff correctly
- [ ] MODIFY falls back to full replacement if diff fails
- [ ] DELETE removes file and cleans empty parent dirs
- [ ] Path traversal blocked at every operation
- [ ] Binary files skipped
- [ ] Each step logged with progress counter
- [ ] Failures stop execution with clear error


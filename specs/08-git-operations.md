# 08 — Git Operations Spec

> All git operations run inside Docker sandbox via subprocess.

---

## Overview

| Operation          | Step | Command                                          |
|--------------------|------|--------------------------------------------------|
| Clone              | 1    | `git clone --depth 1 --single-branch -b <branch>` |
| Create branch      | 2    | `git checkout -b feature/arap-<job_id>`          |
| Configure user     | 2    | `git config user.name / user.email`              |
| Stage changes      | 8    | `git add .`                                      |
| Commit             | 8    | `git commit -m "<message>"`                      |
| Push               | 8    | `git push origin feature/arap-<job_id>`          |

---

## Step 1: Clone

### Command
```bash
git clone --depth 1 --single-branch -b <branch> \
  https://<pat>@dev.azure.com/<org>/<project>/_git/<repo> \
  /workspace/<job_id>
```

### Authentication
- PAT token injected into clone URL: `https://pat:<token>@dev.azure.com/...`
- **Never log the full URL** — redact PAT in all log output

### Redaction
```python
def redact_url(url: str, pat: str) -> str:
    return url.replace(pat, "***")
```

### Validation
- Check exit code == 0
- Verify `/workspace/<job_id>/.git` exists
- Count files: `find /workspace/<job_id> -type f | wc -l`
- Measure total size: `du -sh /workspace/<job_id>`

### Timeout
- **5 minutes** — kill if exceeded

### Error Handling
| Error                    | Detection                  | Action              |
|--------------------------|----------------------------|---------------------|
| Invalid URL              | Exit code 128              | FAILED + log error  |
| Auth failure (401)       | "Authentication failed"    | FAILED + log error  |
| Branch not found         | "Remote branch not found"  | FAILED + log error  |
| Network timeout          | Timeout exceeded           | FAILED + retry 1x   |
| Repo too large           | Size > 500MB               | FAILED + log error  |

---

## Step 2: Branch Setup

### Commands
```bash
cd /workspace/<job_id>

# Configure git user
git config user.name "<user_name>"
git config user.email "<email>"

# Create feature branch
git checkout -b feature/arap-<job_id>
```

### Branch Naming
- Format: `feature/arap-<first_8_chars_of_job_uuid>`
- Example: `feature/arap-a1b2c3d4`

### Validation
- Verify `git branch --show-current` returns the feature branch name
- Verify `git log -1` shows the latest commit on source branch

---

## Step 8: Commit & Push

### Pre-commit Checks
```bash
# Check there are actually changes to commit
git status --porcelain
```
- If empty → skip commit, log warning "No changes to commit"

### Commands
```bash
cd /workspace/<job_id>

git add .
git status                    # Log what's staged
git commit -m "<commit_message>"
git push origin feature/arap-<job_id>
```

### Push Authentication
- Same PAT-in-URL method as clone
- Set remote URL with PAT before push:
```bash
git remote set-url origin https://pat:<token>@dev.azure.com/...
```

### Error Handling
| Error                    | Detection                  | Action              |
|--------------------------|----------------------------|---------------------|
| Nothing to commit        | Empty `git status`         | WARN + skip         |
| Push rejected            | Exit code != 0             | FAILED + log error  |
| Auth failure             | "Authentication failed"    | FAILED + log error  |
| Branch already exists    | "already exists"           | Append `-2` suffix  |

---

## Git Subprocess Wrapper

```python
import subprocess

def run_git(args: list[str], cwd: str, timeout: int = 300) -> tuple[int, str, str]:
    """Run a git command, return (exit_code, stdout, stderr)."""
    result = subprocess.run(
        ["git"] + args,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return result.returncode, result.stdout, result.stderr
```

## Security Rules

1. **Never log PAT tokens** — redact from all output
2. **Never store PAT on disk** — pass via environment variable
3. **Clean up remote URL** after push — remove PAT from `.git/config`
4. **Shallow clone only** — `--depth 1` to minimize data

## Acceptance Criteria

- [ ] Clone succeeds for valid Azure DevOps repos
- [ ] PAT is never visible in logs or terminal output
- [ ] Feature branch created with correct naming convention
- [ ] Git user configured from job input
- [ ] Changes committed with user's commit message
- [ ] Push succeeds to feature branch
- [ ] All git errors handled gracefully with clear messages
- [ ] Timeout kills long-running git operations


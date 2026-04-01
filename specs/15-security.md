# 15 — Security Spec

> PAT handling, secret management, and security boundaries.

---

## Threat Model

| Threat                        | Vector                              | Impact   |
|-------------------------------|-------------------------------------|----------|
| PAT token leakage             | Logs, disk, git config              | Critical |
| Path traversal in plan        | Malicious AI output                 | High     |
| Container escape              | Docker vulnerability                | High     |
| Unauthorized API access       | No auth on API (MVP)                | Medium   |
| Denial of service             | Large repos, long tests             | Medium   |
| Injection via task input      | User input in subprocess commands   | High     |

---

## PAT Token Handling

### Lifecycle

```
User Input (browser)
    │ HTTPS
    ▼
FastAPI (receives in request body)
    │ Pydantic SecretStr (masked in logs)
    ▼
IBM MQ (sent as job message field on EKYCINDSIT.IN queue)
    │ Transient message, consumed by worker
    ▼
Worker (reads from MQ message)
    │ Passed as env var to Docker container
    ▼
Container (uses for git clone + push)
    │ Never written to disk
    ▼
Cleanup (PAT discarded after job completes — never persisted)
```

### Rules

1. **Never log PAT** — Redact from all log output
2. **Never write PAT to disk** — Environment variable only
3. **Mask in API responses** — Pydantic `SecretStr` hides value
4. **Delete after job** — PAT discarded from memory on completion (never persisted to disk or MQ)
5. **HTTPS only** — Frontend → Backend must be HTTPS in production

### Redaction

```python
def redact_sensitive(text: str, pat: str) -> str:
    """Replace PAT with *** in any string."""
    return text.replace(pat, "***") if pat else text
```

Apply redaction to:
- All subprocess stdout/stderr before publishing to logs
- All error messages
- All URLs containing credentials

---

## Input Sanitization

### Task Description
- Max 5000 characters
- Strip HTML tags
- **Never** pass directly to shell commands (use as AI prompt only)

### Repository URL
- Must match Azure DevOps URL pattern
- Validated via regex before use
- No shell metacharacters allowed

### Branch Name
- Alphanumeric, hyphens, underscores, slashes only
- Validated: `^[a-zA-Z0-9._/-]+$`
- Max 200 characters

### Commit Message
- Max 500 characters
- Shell-escaped when passed to `git commit -m`
- No backticks or `$()` substitution allowed

```python
import re

def validate_branch_name(branch: str) -> bool:
    return bool(re.match(r'^[a-zA-Z0-9._/-]+$', branch))

def sanitize_commit_message(msg: str) -> str:
    # Remove shell-dangerous characters
    return re.sub(r'[`$\\]', '', msg)
```

---

## Subprocess Safety

**Never use `shell=True`** with user-provided input.

```python
# ❌ DANGEROUS
subprocess.run(f"git commit -m '{user_input}'", shell=True)

# ✅ SAFE
subprocess.run(["git", "commit", "-m", user_input], shell=False)
```

---

## Path Traversal Prevention

```python
def validate_file_path(workspace_dir: str, relative_path: str) -> bool:
    """Ensure the path stays within workspace."""
    # Block obvious traversals
    if ".." in relative_path:
        return False

    # Resolve and check
    resolved = os.path.realpath(os.path.join(workspace_dir, relative_path))
    workspace_resolved = os.path.realpath(workspace_dir)
    return resolved.startswith(workspace_resolved + os.sep)
```

Applied at:
- Plan validation (step 4)
- Code modification (step 6)
- Every file read/write operation

---

## API Security (MVP vs Production)

| Feature              | MVP        | Production        |
|----------------------|------------|-------------------|
| Authentication       | None       | OAuth 2.0 / SSO   |
| Rate limiting        | None       | 10 req/min/IP     |
| HTTPS                | HTTP local | HTTPS required    |
| CORS                 | localhost  | Specific origins  |
| Input validation     | ✅ Yes     | ✅ Yes            |
| PAT encryption       | Plaintext  | AES-256 at rest   |

---

## IBM MQ Security (MVP)

- No MQ authentication (internal network, SIT environment)
- Production: MQ channel auth records (CHLAUTH), TLS for channel connections
- PAT sent as transient MQ message field — consumed once, never persisted
- Job messages expire after 24 hours (MQ message expiry)
- PAT never stored on MQ queues long-term — consumed immediately by worker

---

## Docker Security

- Containers run with limited resources (see [14-docker-sandbox.md](./14-docker-sandbox.md))
- Future: run as non-root user (`USER 1000`)
- Future: read-only root filesystem (`--read-only`)
- Future: no-new-privileges flag

---

## Acceptance Criteria

- [ ] PAT never appears in logs, terminal, or API responses
- [ ] PAT deleted from memory after job completion (never persisted to MQ or disk)
- [ ] Path traversal blocked at all file operations
- [ ] Branch names validated against safe pattern
- [ ] Commit messages sanitized before shell use
- [ ] No `shell=True` with user input anywhere
- [ ] Subprocess commands use list form (not string)
- [ ] Azure DevOps URL validated before use


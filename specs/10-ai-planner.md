# 10 — AI Planner Spec

> Step 4 of the pipeline. Uses Azure OpenAI to generate a structured execution plan.

---

## Purpose

Given the repo analysis + user's task description, produce a deterministic, reviewable plan of file operations.

## AI Provider

- **Service:** Azure OpenAI
- **Model:** GPT-4o or GPT-4.1 (configurable)
- **Feature:** Structured outputs (JSON mode)
- **Max tokens:** 16,000 (response)
- **Temperature:** 0.1 (low creativity, high consistency)

---

## System Prompt

```
You are an expert software engineer assistant. You analyze codebases and produce
precise, deterministic execution plans for code modifications.

Rules:
1. ONLY output valid JSON matching the provided schema
2. Each step must specify exactly ONE file operation (CREATE, MODIFY, or DELETE)
3. For MODIFY actions, provide a unified diff format
4. For CREATE actions, provide the full file content
5. Keep changes minimal — only modify what's necessary for the task
6. Preserve existing code style and conventions
7. Never introduce breaking changes to existing functionality
8. Provide clear reasoning for each step
9. Assess risk level: low (safe refactor), medium (logic changes), high (breaking changes possible)
```

## User Prompt Template

```
## Task
{task_description}

## Repository Info
- Language: {primary_language}
- Build Tool: {build_tool}
- Test Framework: {test_framework}

## Directory Structure
{directory_tree}

## Key Files Content
{key_files_content}

## Instructions
Produce an execution plan as JSON with the following schema:
{plan_json_schema}
```

## Plan JSON Schema

```json
{
  "summary": "string — high-level description of all changes",
  "steps": [
    {
      "step_id": 1,
      "file_path": "relative/path/to/file.py",
      "action": "CREATE | MODIFY | DELETE",
      "description": "What this step does",
      "content": "Full file content (for CREATE only)",
      "diff": "Unified diff (for MODIFY only)",
      "reasoning": "Why this change is needed"
    }
  ],
  "estimated_files_changed": 3,
  "languages_detected": ["python"],
  "risk_level": "low | medium | high"
}
```

---

## Context Building

### Key Files Content (Max 50KB total)

```python
def build_context(workspace_dir: str, key_files: list[str], max_bytes: int = 50000) -> str:
    context = ""
    for file_path in key_files:
        full_path = os.path.join(workspace_dir, file_path)
        content = read_file(full_path)
        header = f"\n### {file_path}\n```\n"
        footer = "\n```\n"
        entry = header + content + footer

        if len(context.encode()) + len(entry.encode()) > max_bytes:
            break
        context += entry
    return context
```

### Token Budget

| Component             | Max Tokens | Notes                           |
|-----------------------|------------|---------------------------------|
| System prompt         | ~300       | Fixed                           |
| User prompt template  | ~200       | Fixed                           |
| Directory tree        | ~1,000     | Truncated at 200 entries        |
| Key files content     | ~10,000    | Up to 50KB of source            |
| Response              | ~16,000    | Plan JSON                       |
| **Total**             | ~28,000    | Within GPT-4o 128K context      |

---

## API Call

```python
from openai import AzureOpenAI

client = AzureOpenAI(
    api_key=settings.azure_openai_key,
    api_version="2024-10-21",
    azure_endpoint=settings.azure_openai_endpoint,
)

response = client.chat.completions.create(
    model=settings.azure_openai_deployment,
    messages=[
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ],
    response_format={"type": "json_object"},
    temperature=0.1,
    max_tokens=16000,
)

plan_json = json.loads(response.choices[0].message.content)
plan = Plan(**plan_json, job_id=job_id, generated_at=datetime.utcnow())
```

---

## Plan Validation

After receiving AI response, validate:

```python
def validate_plan(plan: Plan, workspace_dir: str) -> list[str]:
    errors = []
    for step in plan.steps:
        # MODIFY/DELETE targets must exist
        if step.action in ("MODIFY", "DELETE"):
            if not os.path.exists(os.path.join(workspace_dir, step.file_path)):
                errors.append(f"Step {step.step_id}: File '{step.file_path}' does not exist")

        # CREATE targets must NOT exist
        if step.action == "CREATE":
            if os.path.exists(os.path.join(workspace_dir, step.file_path)):
                errors.append(f"Step {step.step_id}: File '{step.file_path}' already exists")

        # No operations outside workspace
        resolved = os.path.realpath(os.path.join(workspace_dir, step.file_path))
        if not resolved.startswith(os.path.realpath(workspace_dir)):
            errors.append(f"Step {step.step_id}: Path traversal detected")

    return errors
```

If validation fails → re-prompt AI once with errors, then FAIL if still invalid.

---

## Retry Strategy

| Condition              | Retries | Delay  |
|------------------------|---------|--------|
| API rate limit (429)   | 3       | Exponential (2s, 4s, 8s) |
| API timeout            | 2       | 5s     |
| Invalid JSON response  | 2       | 1s (re-prompt) |
| Plan validation fails  | 1       | 1s (re-prompt with errors) |

---

## Logging

- `[INFO] Building AI context (4 key files, 12KB)`
- `[INFO] Sending plan request to Azure OpenAI...`
- `[INFO] Plan received: 3 steps, risk=low`
- `[INFO] Plan validation: PASSED`
- `[INFO] Waiting for user approval...`

## Acceptance Criteria

- [ ] AI generates valid JSON plan matching schema
- [ ] Plan validation catches path traversal attacks
- [ ] MODIFY targets verified to exist
- [ ] CREATE targets verified to not exist
- [ ] Context stays within token budget
- [ ] Retry logic handles transient API failures
- [ ] Plan stored in-memory and delivered to frontend via API for user review
- [ ] Temperature set low for consistency


"""
AI plan generation module for ARAP worker.

Uses an agentic tool-calling loop with an OpenAI-compatible API (Nvidia NIM by
default).  Instead of a single-shot prompt the LLM can iteratively:
  • read_file / list_directory / find_in_files — explore the repo
  • write_file / apply_edit — propose changes (validated live)
  • finish_plan — deliver the final execution plan

This makes existing-code modifications far more accurate because the LLM reads
the actual file contents before generating edits.
"""
import json
import os
import re
import time
from datetime import datetime, timezone

from openai import OpenAI

from backend.config import settings
from backend.workers.ai_agent import (
    TOOL_DEFINITIONS,
    execute_tool,
)

# ---------------------------------------------------------------------------
# System prompt — tells the LLM how to behave as an agent
# ---------------------------------------------------------------------------

AGENT_SYSTEM_PROMPT = """You are an expert software engineer agent. You have tools to explore a code
repository and propose precise file changes.

## Workflow
1. FIRST, use `list_directory` and `read_file` to understand the existing codebase.
   - Always read files you intend to MODIFY before proposing changes.
   - Use `find_in_files` to locate symbols, imports, usages, etc.
2. THEN, once you fully understand the code, call `finish_plan` with your complete plan.

## Rules for `finish_plan`
- Each step must specify exactly ONE file operation: CREATE, MODIFY, or DELETE.
- For CREATE steps: include full file content in "content".
- For MODIFY steps: include an "edits" array with search/replace pairs:
  {"old_text": "exact text from file", "new_text": "replacement text"}
  The old_text MUST match the file content EXACTLY (whitespace, indentation, etc.).
  You may include multiple edits per file — they are applied in order.
- For DELETE steps: just specify the file_path and action.
- Keep changes minimal — only modify what's necessary for the task.
- Preserve existing code style and conventions.
- Never introduce breaking changes to existing functionality.
- Provide clear reasoning for each step.
- Assess risk_level: "low" (safe refactor), "medium" (logic changes), "high" (breaking changes possible).

## Important
- Do NOT call `write_file` or `apply_edit` during exploration. Those are only
  for live validation. Put all changes in the `finish_plan` call.
- You MUST call `finish_plan` exactly once when you are done. That ends the session.
- If the task is unclear, make your best judgment and explain in the summary.
- Respond ONLY with tool calls — no free-text responses."""


# ---------------------------------------------------------------------------
# Fallback: single-shot prompt (used when tool calling is not supported)
# ---------------------------------------------------------------------------

FALLBACK_SYSTEM_PROMPT = """You are an expert software engineer assistant. You analyze codebases and produce
precise, deterministic execution plans for code modifications.

Rules:
1. ONLY output valid JSON matching the provided schema
2. Each step must specify exactly ONE file operation (CREATE, MODIFY, or DELETE)
3. For MODIFY actions, provide an "edits" array with search/replace pairs:
   [{"old_text": "exact text from file", "new_text": "replacement text"}]
   If search/replace is not feasible, set "diff" to "FULL_REPLACE:\\n" followed
   by the complete new file content.
4. For CREATE actions, provide the full file content in "content"
5. Keep changes minimal — only modify what's necessary for the task
6. Preserve existing code style and conventions
7. Never introduce breaking changes to existing functionality
8. Provide clear reasoning for each step
9. Assess risk level: low (safe refactor), medium (logic changes), high (breaking changes possible)"""

PLAN_SCHEMA = """{
  "summary": "string — high-level description of all changes",
  "steps": [
    {
      "step_id": 1,
      "file_path": "relative/path/to/file",
      "action": "CREATE | MODIFY | DELETE",
      "description": "what this step does",
      "content": "full file content (CREATE only)",
      "edits": [{"old_text": "...", "new_text": "..."}],
      "reasoning": "why this change is needed"
    }
  ],
  "estimated_files_changed": 1,
  "languages_detected": ["python"],
  "risk_level": "low | medium | high"
}"""


def build_context(workspace_dir: str, key_files: list[str], max_bytes: int = 50_000) -> str:
    """Read key files and build context string, respecting max_bytes limit."""
    parts: list[str] = []
    used = 0

    for rel_path in key_files:
        full_path = os.path.join(workspace_dir, rel_path)
        if not os.path.isfile(full_path):
            continue
        try:
            with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
        except OSError:
            continue

        chunk = f"\n### File: {rel_path}\n```\n{content}\n```\n"
        if used + len(chunk.encode()) > max_bytes:
            remaining = max_bytes - used
            if remaining > 200:
                chunk = (
                    f"\n### File: {rel_path} (truncated)\n```\n"
                    f"{content[:remaining - 100]}\n...\n```\n"
                )
                parts.append(chunk)
            break
        parts.append(chunk)
        used += len(chunk.encode())

    return "".join(parts)


# ---------------------------------------------------------------------------
# Agent loop helpers
# ---------------------------------------------------------------------------

def _strip_markdown_fences(text: str) -> str:
    """Strip leading/trailing markdown code fences (```json ... ```) from text."""
    text = text.strip()
    # Remove ```json or ``` at the start
    text = re.sub(r"^```(?:json)?\s*\n?", "", text)
    # Remove ``` at the end
    text = re.sub(r"\n?```\s*$", "", text)
    return text.strip()


def _try_parse_plan_from_text(text: str) -> dict | None:
    """
    Attempt to extract a valid plan dict from free text.
    Handles: raw JSON, markdown-fenced JSON, JSON embedded anywhere in text.
    Returns the plan dict if found and valid, else None.
    """
    if not text:
        return None

    candidates = [
        text,
        _strip_markdown_fences(text),
    ]

    # Also try to extract the first {...} block from the text
    brace_match = re.search(r"\{.*\}", text, re.DOTALL)
    if brace_match:
        candidates.append(brace_match.group(0))

    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict) and "steps" in parsed:
                return parsed
        except (json.JSONDecodeError, ValueError):
            continue
    return None


def _try_parse_finish_plan_args(raw_args: str) -> dict | None:
    """
    Parse finish_plan tool call arguments, with fallback for truncated JSON.
    Returns the plan dict or None.
    """
    try:
        parsed = json.loads(raw_args)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Try stripping markdown fences first
    cleaned = _strip_markdown_fences(raw_args)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    return None


# ---------------------------------------------------------------------------
# Agent loop
# ---------------------------------------------------------------------------

def _is_gemini(base_url: str) -> bool:
    """Return True if the configured base URL is a Google Gemini endpoint."""
    return "generativelanguage.googleapis.com" in (base_url or "")


def _run_agent_loop(
    client: OpenAI,
    workspace_dir: str,
    task_description: str,
    repo_analysis: dict,
    publish_log,
    max_iterations: int = 200,
    extra_body: dict | None = None,
) -> dict:
    """
    Run the agentic tool-calling loop.

    Returns the plan dict produced by the LLM's `finish_plan` call.
    Raises RuntimeError if the agent doesn't produce a plan within max_iterations.

    Key behaviours:
    - tool_choice="auto" for Gemini (which doesn't support "required");
      tool_choice="required" for all other providers.
    - finish_plan is scanned first in each tool_calls batch so it always wins.
    - Free text responses are parsed for embedded JSON as a best-effort rescue.
    - A specific nudge message guides the model back when it goes off-rails.
    """
    # Gemini's OpenAI-compat layer does not support tool_choice="required"
    _gemini = _is_gemini(settings.openai_api_base)
    _tool_choice = "auto" if _gemini else "required"
    tree = repo_analysis.get("directory_tree", "")
    key_files = repo_analysis.get("key_files", [])

    user_message = f"""## Task
{task_description}

## Repository Analysis
- Language: {repo_analysis.get('primary_language', 'unknown')}
- Build tool: {repo_analysis.get('build_tool', 'unknown')}
- Test framework: {repo_analysis.get('test_framework', 'unknown')}
- Files: {repo_analysis.get('file_count', 0)}

## Directory Structure
```
{tree}
```

## Key Files (already identified)
{json.dumps(key_files)}

Start by exploring the repository to understand the codebase, then produce a plan using `finish_plan`."""

    messages = [
        {"role": "system", "content": AGENT_SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    # Track consecutive no-tool-call responses so we can bail early
    consecutive_text_responses = 0

    for iteration in range(1, max_iterations + 1):
        publish_log("INFO", f"Agent iteration {iteration}/{max_iterations}...")
        time.sleep(2)  # brief pause to avoid hitting rate limits in quick loops
        try:
            response = client.chat.completions.create(
                model=settings.openai_model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                # "required" forces the model to always call a tool — prevents
                # the model from drifting into free-text narration mid-loop.
                # Gemini's compat layer only supports "auto" / "none".
                tool_choice=_tool_choice,
                temperature=0.1,
                max_tokens=16384,
                **({"extra_body": extra_body} if extra_body else {}),
            )
        except Exception as exc:
            publish_log("WARN", f"API call failed on iteration {iteration}: {exc}")
            if iteration >= 3:
                raise RuntimeError(f"Agent API call failed after {iteration} iterations: {exc}")
            time.sleep(2 ** iteration)
            continue

        choice = response.choices[0]
        assistant_message = choice.message
        finish_reason = choice.finish_reason

        publish_log("INFO", f"  finish_reason={finish_reason}, "
                    f"tool_calls={len(assistant_message.tool_calls or [])}")

        # Append the assistant message — preserve reasoning_details if present
        # so the model can continue reasoning from where it left off (OpenRouter)
        msg_dict = assistant_message.model_dump(exclude_none=True)
        reasoning_details = getattr(assistant_message, "reasoning_details", None)
        if reasoning_details:
            msg_dict["reasoning_details"] = reasoning_details
        messages.append(msg_dict)

        # ----------------------------------------------------------------
        # Case 1: Model returned text instead of a tool call
        # ----------------------------------------------------------------
        if not assistant_message.tool_calls:
            consecutive_text_responses += 1
            content = assistant_message.content or ""

            publish_log("WARN",
                        f"No tool calls in iteration {iteration} "
                        f"(finish_reason={finish_reason}). "
                        f"Attempting to rescue plan from text response...")

            # Try to extract a valid plan from the text
            plan_dict = _try_parse_plan_from_text(content)
            if plan_dict:
                publish_log("INFO", f"  Rescued plan from text response at iteration {iteration}")
                return plan_dict

            # Give up after 3 consecutive text responses
            if consecutive_text_responses >= 3:
                raise RuntimeError(
                    f"Agent returned text instead of tool calls {consecutive_text_responses} "
                    f"times in a row. Last response (first 500 chars): {content[:500]}"
                )

            # Nudge with a very specific instruction
            messages.append({
                "role": "user",
                "content": (
                    "You MUST respond with a tool call. Do NOT write free text. "
                    "If you have finished exploring the repository, call `finish_plan` now "
                    "with the complete execution plan. "
                    "If you need more information, call `read_file` or `list_directory`."
                ),
            })
            continue

        consecutive_text_responses = 0  # reset on successful tool call

        # ----------------------------------------------------------------
        # Case 2: finish_plan is in this batch — scan for it first
        # ----------------------------------------------------------------
        finish_plan_call = next(
            (tc for tc in assistant_message.tool_calls if tc.function.name == "finish_plan"),
            None,
        )
        if finish_plan_call:
            plan_dict = _try_parse_finish_plan_args(finish_plan_call.function.arguments)
            if plan_dict is not None:
                publish_log("INFO", f"Agent finished after {iteration} iteration(s)")
                return plan_dict
            # Arguments were unparseable — treat as malformed, nudge
            publish_log("WARN",
                        f"finish_plan arguments could not be parsed at iteration {iteration}. "
                        f"Raw (first 200): {finish_plan_call.function.arguments[:200]!r}")
            messages.append({
                "role": "tool",
                "tool_call_id": finish_plan_call.id,
                "content": json.dumps({
                    "error": "finish_plan arguments were not valid JSON. "
                             "Please call finish_plan again with a valid JSON object."
                }),
            })
            messages.append({
                "role": "user",
                "content": (
                    "Your finish_plan call contained invalid JSON. "
                    "Please call `finish_plan` again with a correctly formatted plan object."
                ),
            })
            continue

        # ----------------------------------------------------------------
        # Case 3: Normal tool calls (not finish_plan)
        # ----------------------------------------------------------------
        for tool_call in assistant_message.tool_calls:
            fn_name = tool_call.function.name

            # finish_plan already handled above — skip if it appears again
            if fn_name == "finish_plan":
                continue

            try:
                fn_args = json.loads(tool_call.function.arguments)
            except json.JSONDecodeError:
                fn_args = {}
                publish_log("WARN", f"  Could not parse args for {fn_name} — using empty dict")

            result = execute_tool(fn_name, fn_args, workspace_dir, publish_log)

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": result,
            })

    raise RuntimeError(f"Agent exhausted {max_iterations} iterations without producing a plan")



# ---------------------------------------------------------------------------
# Fallback: single-shot generation (no tool calling)
# ---------------------------------------------------------------------------

def _run_single_shot(
    client: OpenAI,
    workspace_dir: str,
    task_description: str,
    repo_analysis: dict,
    publish_log,
    extra_body: dict | None = None,
) -> dict:
    """
    Fallback single-shot plan generation for models that don't support tool calling.
    """
    context = build_context(workspace_dir, repo_analysis.get("key_files", []))
    tree = repo_analysis.get("directory_tree", "")

    user_prompt = f"""## Task
{task_description}

## Repository Analysis
- Language: {repo_analysis.get('primary_language', 'unknown')}
- Build tool: {repo_analysis.get('build_tool', 'unknown')}
- Test framework: {repo_analysis.get('test_framework', 'unknown')}
- Files: {repo_analysis.get('file_count', 0)}

## Directory Structure
```
{tree}
```

## Key File Contents
{context}

## Required Output Schema
{PLAN_SCHEMA}

CRITICAL: For MODIFY steps, prefer using "edits" with search/replace pairs.
Respond ONLY with valid JSON matching the schema above. No markdown fences, no explanation."""

    last_error = None
    for attempt in range(1, 4):
        try:
            publish_log("INFO", f"Calling OpenAI single-shot (attempt {attempt}/3)...")
            # Gemini's compat layer supports response_format but only on specific models;
            # skip it to avoid 400 errors and rely on prompt-level JSON instruction instead.
            extra_kwargs: dict = {}
            if not _is_gemini(settings.openai_api_base):
                extra_kwargs["response_format"] = {"type": "json_object"}
            if extra_body:
                extra_kwargs["extra_body"] = extra_body
            response = client.chat.completions.create(
                model=settings.openai_model,
                messages=[
                    {"role": "system", "content": FALLBACK_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
                max_tokens=8192,
                **extra_kwargs,
            )
            raw = response.choices[0].message.content.strip()
            return json.loads(_strip_markdown_fences(raw))
        except Exception as e:
            last_error = e
            publish_log("WARN", f"Single-shot attempt {attempt} failed: {e}")
            if attempt < 3:
                time.sleep(2 ** attempt)

    raise RuntimeError(f"Single-shot plan generation failed after 3 attempts: {last_error}")


# ---------------------------------------------------------------------------
# Public API — generate_plan (unchanged signature)
# ---------------------------------------------------------------------------

def generate_plan(
    job_id: str,
    task_description: str,
    repo_analysis: dict,
    workspace_dir: str,
    publish_log,
) -> dict:
    """
    Generate an execution plan using the agentic tool-calling loop.

    Signature is unchanged from the original single-shot version so that
    worker.py requires zero changes.

    Falls back to single-shot mode if tool calling raises an error
    (e.g. model doesn't support function calling).
    """
    client = OpenAI(
        api_key=settings.openai_api_key,
        base_url=settings.openai_api_base,
    )

    reasoning_enabled = getattr(settings, "openai_reasoning_enabled", False)
    extra_body = {"reasoning": {"enabled": True}} if reasoning_enabled else {}

    max_iter = getattr(settings, "agent_max_iterations", 200)

    try:
        publish_log("INFO", f"Starting agentic plan generation (provider: {settings.openai_api_base}, model: {settings.openai_model}, reasoning: {reasoning_enabled})...")
        plan_dict = _run_agent_loop(
            client, workspace_dir, task_description, repo_analysis, publish_log,
            max_iterations=max_iter,
            extra_body=extra_body,
        )
    except Exception as agent_err:
        publish_log("WARN", f"Agent mode failed: {agent_err} — falling back to single-shot")
        plan_dict = _run_single_shot(
            client, workspace_dir, task_description, repo_analysis, publish_log,
            extra_body=extra_body,
        )

    # ---- Attach metadata & normalise ----------------------------------
    plan_dict["job_id"] = job_id
    plan_dict.setdefault("generated_at", datetime.now(timezone.utc).isoformat())
    plan_dict.setdefault("summary", "No summary provided.")
    plan_dict.setdefault("risk_level", "low")
    plan_dict.setdefault("estimated_files_changed", 0)

    if not isinstance(plan_dict.get("languages_detected"), list):
        plan_dict["languages_detected"] = []

    if not isinstance(plan_dict.get("steps"), list):
        plan_dict["steps"] = []

    # Normalise each step
    for step in plan_dict["steps"]:
        step.setdefault("file_path", "")
        step.setdefault("action", "MODIFY")
        step.setdefault("description", "")
        step.setdefault("reasoning", "")

        # Ensure step is consumable by code_modifier
        _normalise_step(step)

    # Validate
    errors = validate_plan(plan_dict, workspace_dir)
    if errors:
        publish_log("WARN", f"Plan validation warnings: {errors}")

    publish_log(
        "INFO",
        f"Plan generated: {len(plan_dict.get('steps', []))} steps, "
        f"risk={plan_dict.get('risk_level')}",
    )
    return plan_dict


def _normalise_step(step: dict) -> None:
    """
    Ensure every step is consumable by code_modifier.apply_plan().

    - CREATE steps must have "content".
    - MODIFY steps must have either "edits" (preferred) or "diff" (legacy).
      If the LLM returned "edits", we keep them and ensure "diff" is absent
      so code_modifier uses the new edits path.
    """
    action = step.get("action", "").upper()

    if action == "CREATE":
        step.setdefault("content", "")

    elif action == "MODIFY":
        edits = step.get("edits")
        diff = step.get("diff")
        content = step.get("content")

        if edits and isinstance(edits, list) and len(edits) > 0:
            # Preferred path — edits are present
            # Remove diff/content so code_modifier uses edits
            step.pop("diff", None)
            step.pop("content", None)
        elif content and not diff:
            # LLM returned full content in "content" for a MODIFY — wrap as FULL_REPLACE
            step["diff"] = f"FULL_REPLACE:\n{content}"
            step.pop("content", None)
        elif not diff and not edits:
            # No edits and no diff — nothing to apply
            pass

    elif action == "DELETE":
        pass  # nothing extra needed


def validate_plan(plan_dict: dict, workspace_dir: str) -> list[str]:
    """
    Validate plan steps for path safety and file existence.
    Returns list of error strings (empty = valid).
    """
    errors: list[str] = []
    steps = plan_dict.get("steps", [])

    for step in steps:
        file_path = step.get("file_path", "")
        action = step.get("action", "")

        # Block path traversal
        if ".." in file_path:
            errors.append(
                f"Step {step.get('step_id')}: path traversal detected in '{file_path}'"
            )
            continue

        # Ensure path stays within workspace
        full_path = os.path.realpath(os.path.join(workspace_dir, file_path))
        workspace_real = os.path.realpath(workspace_dir)
        if not full_path.startswith(workspace_real + os.sep) and full_path != workspace_real:
            errors.append(
                f"Step {step.get('step_id')}: path '{file_path}' escapes workspace"
            )
            continue

        if action in ("MODIFY", "DELETE"):
            if not os.path.isfile(full_path):
                errors.append(
                    f"Step {step.get('step_id')}: {action} target '{file_path}' does not exist"
                )
        elif action == "CREATE":
            if os.path.isfile(full_path):
                errors.append(
                    f"Step {step.get('step_id')}: CREATE target '{file_path}' already exists"
                )

    return errors

"""
Code modification engine for ARAP worker.
Applies CREATE, MODIFY, and DELETE operations from an AI-generated plan.

Supports two modification strategies:
  1. **Edits (search/replace)** — preferred, produced by the agentic tool-calling
     planner.  Each edit specifies an exact `old_text` → `new_text` replacement.
  2. **Unified diffs** — legacy fallback, using `whatthepatch` for pure-Python
     diff parsing & application.  Includes a multi-strategy fallback chain so
     that malformed, truncated, or non-standard diffs from the LLM still succeed.
"""
import logging
import os
import re
from typing import Callable

import whatthepatch

logger = logging.getLogger(__name__)

LogFn = Callable[[str, str], None]


# ---------------------------------------------------------------------------
# Path safety
# ---------------------------------------------------------------------------

def is_safe_path(workspace_dir: str, file_path: str) -> bool:
    """Ensure path stays within workspace, block .. traversal."""
    if ".." in file_path:
        return False
    full = os.path.realpath(os.path.join(workspace_dir, file_path))
    workspace_real = os.path.realpath(workspace_dir)
    return full.startswith(workspace_real + os.sep) or full == workspace_real


# ---------------------------------------------------------------------------
# CREATE
# ---------------------------------------------------------------------------

def create_file(workspace_dir: str, file_path: str, content: str, publish_log: LogFn) -> None:
    """Create file with content, create parent dirs, refuse to overwrite."""
    if not is_safe_path(workspace_dir, file_path):
        raise RuntimeError(f"Unsafe path rejected: {file_path}")

    full_path = os.path.join(workspace_dir, file_path)
    if os.path.exists(full_path):
        raise RuntimeError(f"CREATE refused: file already exists: {file_path}")

    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, "w", encoding="utf-8") as f:
        f.write(content)
    publish_log("INFO", f"Created: {file_path}")


# ---------------------------------------------------------------------------
# MODIFY — helpers
# ---------------------------------------------------------------------------

def _looks_like_unified_diff(text: str) -> bool:
    """Return True if the string appears to contain unified-diff markers."""
    return bool(re.search(r"^(---|\+\+\+|@@\s)", text, re.MULTILINE))


def _ensure_trailing_newline(text: str) -> str:
    return text if text.endswith("\n") else text + "\n"


def _apply_diff_whatthepatch(original_text: str, diff_text: str) -> str | None:
    """
    Use whatthepatch to apply a unified diff to `original_text`.
    Returns the patched text, or None if the diff cannot be parsed/applied.
    """
    try:
        diffs = list(whatthepatch.parse_patch(diff_text))
    except Exception as exc:
        logger.debug(f"whatthepatch parse failed: {exc}")
        return None

    if not diffs:
        logger.debug("whatthepatch: no diffs parsed")
        return None

    for diff in diffs:
        if diff.changes is None:
            continue
        try:
            result = whatthepatch.apply_diff(diff, original_text)
        except Exception as exc:
            logger.debug(f"whatthepatch apply_diff failed: {exc}")
            return None

        if result is None:
            logger.debug("whatthepatch apply_diff returned None (hunk mismatch)")
            return None

        # whatthepatch.apply_diff returns a list of lines (str)
        patched = "\n".join(result)
        # Preserve trailing newline if original had one
        if original_text.endswith("\n") and not patched.endswith("\n"):
            patched += "\n"
        return patched

    return None


def _reconstruct_from_diff_lines(diff_text: str) -> str | None:
    """
    Last-resort fallback: reconstruct file content from the '+' lines and
    context lines of a unified diff (dropping '-' lines).
    Returns None if there are no useful lines.
    """
    lines: list[str] = []
    for raw_line in diff_text.splitlines():
        if raw_line.startswith("+++") or raw_line.startswith("---"):
            continue
        if raw_line.startswith("@@"):
            continue
        if raw_line.startswith("+"):
            lines.append(raw_line[1:])
        elif raw_line.startswith("-"):
            continue  # removed line
        elif raw_line.startswith(" "):
            lines.append(raw_line[1:])  # context line
        elif not raw_line.startswith("\\"):
            # Unknown prefix — treat as context
            lines.append(raw_line)

    if not lines:
        return None
    content = "\n".join(lines)
    return _ensure_trailing_newline(content)


# ---------------------------------------------------------------------------
# MODIFY — search/replace edits (preferred, from agentic planner)
# ---------------------------------------------------------------------------

def apply_edits(
    workspace_dir: str,
    file_path: str,
    edits: list[dict],
    publish_log: LogFn,
) -> None:
    """
    Apply a list of search/replace edits to an existing file.

    Each edit is a dict with {"old_text": str, "new_text": str}.
    Edits are applied sequentially against the current file content.

    Raises RuntimeError if any old_text is not found in the file.
    """
    if not is_safe_path(workspace_dir, file_path):
        raise RuntimeError(f"Unsafe path rejected: {file_path}")

    full_path = os.path.join(workspace_dir, file_path)

    try:
        with open(full_path, "r", encoding="utf-8") as f:
            content = f.read()
    except FileNotFoundError:
        raise RuntimeError(f"MODIFY target not found: {file_path}")

    for idx, edit in enumerate(edits, start=1):
        old_text = edit.get("old_text", "")
        new_text = edit.get("new_text", "")

        if not old_text:
            publish_log("WARN", f"  Edit {idx}: empty old_text — skipping")
            continue

        if old_text not in content:
            # Try a whitespace-normalised match as fallback
            normalised = _whitespace_flexible_replace(content, old_text, new_text)
            if normalised is not None:
                content = normalised
                publish_log("INFO", f"  Edit {idx}: applied (whitespace-flexible match)")
                continue
            raise RuntimeError(
                f"Edit {idx} for {file_path}: old_text not found in file.\n"
                f"  Expected: {old_text[:200]!r}"
            )

        # Replace first occurrence only
        content = content.replace(old_text, new_text, 1)
        publish_log("INFO", f"  Edit {idx}: applied")

    with open(full_path, "w", encoding="utf-8") as f:
        f.write(content)
    publish_log("INFO", f"Modified (search/replace edits): {file_path}")


def _whitespace_flexible_replace(
    content: str, old_text: str, new_text: str
) -> str | None:
    """
    Attempt to match old_text with flexible whitespace.

    Handles the common case where the LLM's old_text has slightly different
    indentation (spaces vs tabs, trailing whitespace, etc.) from the actual file.

    Returns the modified content, or None if no match was found.
    """
    # Build a regex that matches each line of old_text with flexible leading whitespace
    old_lines = old_text.splitlines(keepends=True)
    if not old_lines:
        return None

    # Escape each line and allow flexible leading whitespace
    pattern_parts = []
    for line in old_lines:
        stripped = line.rstrip("\n\r")
        # Escape the non-whitespace part, allow flexible leading whitespace
        leading_ws = len(stripped) - len(stripped.lstrip())
        core = re.escape(stripped.lstrip())
        if core:
            pattern_parts.append(r"[ \t]{0,10}" + core)
        else:
            # Empty/whitespace-only line
            pattern_parts.append(r"[ \t]*")

    pattern = r"\n?".join(pattern_parts)
    try:
        match = re.search(pattern, content)
    except re.error:
        return None

    if match:
        return content[:match.start()] + new_text + content[match.end():]
    return None


# ---------------------------------------------------------------------------
# MODIFY — main entry (legacy diff path)
# ---------------------------------------------------------------------------

def modify_file(workspace_dir: str, file_path: str, diff: str, publish_log: LogFn) -> None:
    """
    Apply a code change to an existing file.

    Strategy (in order):
      1. FULL_REPLACE: sentinel  -> write content verbatim.
      2. Not a unified diff      -> treat diff value as full file content.
      3. whatthepatch apply_diff  -> pure-Python diff application (handles
         malformed headers, missing trailing newlines, fuzz, etc.).
      4. Reconstruct from diff   -> extract '+' and context lines, overwrite.
    """
    if not is_safe_path(workspace_dir, file_path):
        raise RuntimeError(f"Unsafe path rejected: {file_path}")

    full_path = os.path.join(workspace_dir, file_path)

    # ---- Strategy 1: explicit full-replace sentinel -----------------------
    if diff.startswith("FULL_REPLACE:"):
        content = diff[len("FULL_REPLACE:"):].lstrip("\n")
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)
        publish_log("INFO", f"Modified (full replace): {file_path}")
        return

    # ---- Strategy 2: LLM returned full file content, not a diff -----------
    if not _looks_like_unified_diff(diff):
        publish_log("WARN", f"diff for {file_path} is not a unified diff — using full replace")
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(diff)
        publish_log("INFO", f"Modified (full replace fallback): {file_path}")
        return

    # ---- Read original file -----------------------------------------------
    try:
        with open(full_path, "r", encoding="utf-8") as f:
            original = f.read()
    except FileNotFoundError:
        raise RuntimeError(f"MODIFY target not found: {file_path}")

    # ---- Strategy 3: whatthepatch -----------------------------------------
    patched = _apply_diff_whatthepatch(original, _ensure_trailing_newline(diff))
    if patched is not None:
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(patched)
        publish_log("INFO", f"Modified: {file_path}")
        return

    # ---- Strategy 4: reconstruct from diff lines --------------------------
    publish_log("WARN", f"whatthepatch could not apply diff for {file_path} — reconstructing from diff lines")
    reconstructed = _reconstruct_from_diff_lines(diff)
    if reconstructed is not None:
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(reconstructed)
        publish_log("INFO", f"Modified (reconstructed from diff): {file_path}")
        return

    raise RuntimeError(
        f"All modification strategies failed for {file_path}. "
        f"Diff starts with: {diff[:200]!r}"
    )


# ---------------------------------------------------------------------------
# DELETE
# ---------------------------------------------------------------------------

def delete_file(workspace_dir: str, file_path: str, publish_log: LogFn) -> None:
    """Delete file, clean up empty parent dirs."""
    if not is_safe_path(workspace_dir, file_path):
        raise RuntimeError(f"Unsafe path rejected: {file_path}")

    full_path = os.path.join(workspace_dir, file_path)
    if not os.path.isfile(full_path):
        raise RuntimeError(f"DELETE target not found: {file_path}")

    os.remove(full_path)
    publish_log("INFO", f"Deleted: {file_path}")

    # Clean up empty parent directories (up to workspace root)
    parent = os.path.dirname(full_path)
    workspace_real = os.path.realpath(workspace_dir)
    while os.path.realpath(parent) != workspace_real:
        try:
            os.rmdir(parent)  # only removes if empty
            parent = os.path.dirname(parent)
        except OSError:
            break


# ---------------------------------------------------------------------------
# apply_plan — orchestrator
# ---------------------------------------------------------------------------

def apply_plan(workspace_dir: str, plan_dict: dict, publish_log: LogFn) -> None:
    """
    Execute all plan steps in order.
    Logs progress as [N/total] ACTION file_path.

    MODIFY steps are handled via two paths:
      - "edits" (preferred): list of {old_text, new_text} search/replace pairs
      - "diff" (legacy): unified diff or FULL_REPLACE string
    """
    steps = plan_dict.get("steps", [])
    total = len(steps)

    if total == 0:
        publish_log("WARN", "Plan has no steps — nothing to apply")
        return

    for i, step in enumerate(steps, start=1):
        action = step.get("action", "").upper()
        file_path = step.get("file_path", "")
        publish_log("INFO", f"[{i}/{total}] {action} {file_path}")

        if not is_safe_path(workspace_dir, file_path):
            raise RuntimeError(f"Step {i}: unsafe path '{file_path}'")

        if action == "CREATE":
            content = step.get("content", "")
            if content is None:
                raise RuntimeError(f"Step {i}: CREATE missing content for '{file_path}'")
            create_file(workspace_dir, file_path, content, publish_log)

        elif action == "MODIFY":
            edits = step.get("edits")
            diff = step.get("diff", "")

            if edits and isinstance(edits, list) and len(edits) > 0:
                # Preferred path — search/replace edits from agentic planner
                apply_edits(workspace_dir, file_path, edits, publish_log)
            elif diff:
                # Legacy path — unified diff or FULL_REPLACE
                modify_file(workspace_dir, file_path, diff, publish_log)
            else:
                raise RuntimeError(
                    f"Step {i}: MODIFY missing both 'edits' and 'diff' for '{file_path}'"
                )

        elif action == "DELETE":
            delete_file(workspace_dir, file_path, publish_log)

        else:
            raise RuntimeError(f"Step {i}: unknown action '{action}'")

    publish_log("INFO", f"All {total} plan steps applied successfully")

"""
Agentic tool-calling engine for AI-driven code generation and modification.

Instead of a single-shot API call that must guess file contents, this module
provides an iterative agent loop where the LLM can:
  - read_file       — read any file in the workspace
  - list_directory   — explore the repo structure
  - find_in_files    — search for text/patterns across the codebase
  - write_file       — create a new file (full content)
  - apply_edit       — surgical search-and-replace on existing files
  - finish_plan      — signal completion and return the final plan

The agent reads before it writes, making existing-code modifications far more
accurate than a one-shot prompt.
"""
import json
import logging
import os
import re
from typing import Callable

from backend.workers.repo_analyzer import EXCLUDE_DIRS

logger = logging.getLogger(__name__)

LogFn = Callable[[str, str], None]

# Maximum file content bytes returned per tool call (to avoid blowing context)
_MAX_READ_BYTES = 60_000_00
# Maximum search results
_MAX_SEARCH_RESULTS = 300


# ---------------------------------------------------------------------------
# Path safety helpers
# ---------------------------------------------------------------------------

def _safe_resolve(workspace_dir: str, rel_path: str) -> str | None:
    """Resolve a relative path within the workspace. Returns None if unsafe."""
    if ".." in rel_path:
        return None
    full = os.path.realpath(os.path.join(workspace_dir, rel_path))
    ws_real = os.path.realpath(workspace_dir)
    if full == ws_real or full.startswith(ws_real + os.sep):
        return full
    return None


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

def tool_read_file(workspace_dir: str, arguments: dict) -> str:
    """Read a file from the workspace and return its content."""
    rel_path = arguments.get("path", "")
    full = _safe_resolve(workspace_dir, rel_path)
    if full is None:
        return json.dumps({"error": f"Unsafe or invalid path: {rel_path}"})
    if not os.path.isfile(full):
        return json.dumps({"error": f"File not found: {rel_path}"})
    try:
        with open(full, "r", encoding="utf-8", errors="replace") as f:
            content = f.read(_MAX_READ_BYTES)
        truncated = os.path.getsize(full) > _MAX_READ_BYTES
        return json.dumps({
            "path": rel_path,
            "content": content,
            "truncated": truncated,
            "size_bytes": os.path.getsize(full),
        })
    except OSError as exc:
        return json.dumps({"error": f"Cannot read {rel_path}: {exc}"})


def tool_list_directory(workspace_dir: str, arguments: dict) -> str:
    """List contents of a directory in the workspace."""
    rel_path = arguments.get("path", ".")
    full = _safe_resolve(workspace_dir, rel_path)
    if full is None:
        return json.dumps({"error": f"Unsafe or invalid path: {rel_path}"})
    if not os.path.isdir(full):
        return json.dumps({"error": f"Not a directory: {rel_path}"})
    try:
        entries = sorted(os.listdir(full))
        result = []
        for entry in entries:
            if entry in EXCLUDE_DIRS:
                continue
            entry_path = os.path.join(full, entry)
            is_dir = os.path.isdir(entry_path)
            result.append({
                "name": entry + ("/" if is_dir else ""),
                "type": "directory" if is_dir else "file",
                "size": os.path.getsize(entry_path) if not is_dir else None,
            })
        return json.dumps({"path": rel_path, "entries": result})
    except OSError as exc:
        return json.dumps({"error": f"Cannot list {rel_path}: {exc}"})


def tool_find_in_files(workspace_dir: str, arguments: dict) -> str:
    """Search for a text pattern across all files in the workspace."""
    pattern = arguments.get("pattern", "")
    file_glob = arguments.get("file_pattern", "")  # e.g., "*.java", "*.py"
    if not pattern:
        return json.dumps({"error": "pattern is required"})

    try:
        regex = re.compile(pattern, re.IGNORECASE)
    except re.error as exc:
        return json.dumps({"error": f"Invalid regex: {exc}"})

    matches = []
    for root, dirs, files in os.walk(workspace_dir):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for fname in files:
            if file_glob and not _matches_glob(fname, file_glob):
                continue
            fpath = os.path.join(root, fname)
            rel = os.path.relpath(fpath, workspace_dir).replace("\\", "/")
            try:
                with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                    for line_no, line in enumerate(f, 1):
                        if regex.search(line):
                            matches.append({
                                "file": rel,
                                "line": line_no,
                                "text": line.rstrip()[:200],
                            })
                            if len(matches) >= _MAX_SEARCH_RESULTS:
                                return json.dumps({
                                    "matches": matches,
                                    "truncated": True,
                                })
            except (OSError, UnicodeDecodeError):
                continue

    return json.dumps({"matches": matches, "truncated": False})


def _matches_glob(filename: str, pattern: str) -> bool:
    """Simple glob matching: *.py, *.java, etc."""
    if pattern.startswith("*."):
        return filename.endswith(pattern[1:])
    return pattern in filename


# ---------------------------------------------------------------------------
# Tool definitions for OpenAI function calling
# ---------------------------------------------------------------------------

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": (
                "Read the full content of a file in the repository. "
                "Use this to inspect existing code before making modifications."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative file path from repo root, e.g. 'src/main/java/App.java'",
                    },
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_directory",
            "description": (
                "List all files and subdirectories in a directory. "
                "Use this to explore the repository structure."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative directory path from repo root. Use '.' for root.",
                    },
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_in_files",
            "description": (
                "Search for a text or regex pattern across all files in the repository. "
                "Returns matching file paths, line numbers, and line content."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "Text or regex pattern to search for (case-insensitive).",
                    },
                    "file_pattern": {
                        "type": "string",
                        "description": "Optional file glob to restrict search, e.g. '*.java', '*.py'.",
                    },
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": (
                "Create a NEW file with the given content. "
                "Use this for CREATE operations. The file must not already exist."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative file path to create.",
                    },
                    "content": {
                        "type": "string",
                        "description": "Complete content for the new file.",
                    },
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "apply_edit",
            "description": (
                "Apply a surgical edit to an existing file using search-and-replace. "
                "Provide the EXACT text to find (old_text) and its replacement (new_text). "
                "The old_text must match EXACTLY as it appears in the file (including whitespace and indentation). "
                "For multiple edits to the same file, call this tool multiple times."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative file path to modify.",
                    },
                    "old_text": {
                        "type": "string",
                        "description": "Exact text to find in the file. Must match precisely.",
                    },
                    "new_text": {
                        "type": "string",
                        "description": "Replacement text. Use empty string to delete the old_text.",
                    },
                },
                "required": ["path", "old_text", "new_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finish_plan",
            "description": (
                "Signal that you have finished all exploration and planning. "
                "Provide the final execution plan as a JSON object. "
                "Call this ONLY when you are done with ALL tool calls and ready to present the plan."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "summary": {
                        "type": "string",
                        "description": "High-level description of all changes.",
                    },
                    "steps": {
                        "type": "array",
                        "description": "Ordered list of file operations.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "step_id": {"type": "integer"},
                                "file_path": {"type": "string", "description": "Relative path."},
                                "action": {
                                    "type": "string",
                                    "enum": ["CREATE", "MODIFY", "DELETE"],
                                },
                                "description": {"type": "string"},
                                "reasoning": {"type": "string"},
                                "content": {
                                    "type": "string",
                                    "description": "Full file content (CREATE only).",
                                },
                                "edits": {
                                    "type": "array",
                                    "description": "List of search/replace edits (MODIFY only).",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "old_text": {"type": "string"},
                                            "new_text": {"type": "string"},
                                        },
                                        "required": ["old_text", "new_text"],
                                    },
                                },
                            },
                            "required": ["step_id", "file_path", "action", "description"],
                        },
                    },
                    "estimated_files_changed": {"type": "integer"},
                    "languages_detected": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "risk_level": {
                        "type": "string",
                        "enum": ["low", "medium", "high"],
                    },
                },
                "required": ["summary", "steps", "estimated_files_changed", "languages_detected", "risk_level"],
            },
        },
    },
]

# Map tool names to handler functions
TOOL_HANDLERS = {
    "read_file": tool_read_file,
    "list_directory": tool_list_directory,
    "find_in_files": tool_find_in_files,
}


def execute_tool(
    tool_name: str,
    arguments: dict,
    workspace_dir: str,
    publish_log: LogFn,
) -> str:
    """
    Execute a tool call and return the result as a string.
    For write_file and apply_edit, the actions are recorded but NOT applied to
    disk — they are deferred to the plan-apply step after user approval.
    """
    if tool_name in TOOL_HANDLERS:
        publish_log("DEBUG", f"  🔧 Tool: {tool_name}({_summarise_args(arguments)})")
        return TOOL_HANDLERS[tool_name](workspace_dir, arguments)

    if tool_name == "write_file":
        path = arguments.get("path", "")
        full = _safe_resolve(workspace_dir, path)
        if full is None:
            return json.dumps({"error": f"Unsafe path: {path}"})
        if os.path.exists(full):
            return json.dumps({"error": f"File already exists: {path}. Use apply_edit for modifications."})
        publish_log("DEBUG", f"  🔧 Tool: write_file({path}) — recorded for plan")
        return json.dumps({"status": "recorded", "path": path, "message": "File creation recorded in plan."})

    if tool_name == "apply_edit":
        path = arguments.get("path", "")
        full = _safe_resolve(workspace_dir, path)
        if full is None:
            return json.dumps({"error": f"Unsafe path: {path}"})
        if not os.path.isfile(full):
            return json.dumps({"error": f"File not found: {path}. Use write_file for new files."})
        # Validate the old_text actually exists in the file
        old_text = arguments.get("old_text", "")
        try:
            with open(full, "r", encoding="utf-8") as f:
                content = f.read()
        except OSError as exc:
            return json.dumps({"error": f"Cannot read {path}: {exc}"})

        if old_text not in content:
            # Try to help the LLM by showing nearby content
            return json.dumps({
                "error": f"old_text not found in {path}. The text must match EXACTLY.",
                "hint": "Use read_file to see the exact content, then copy the text precisely.",
            })
        publish_log("DEBUG", f"  🔧 Tool: apply_edit({path}) — validated & recorded for plan")
        return json.dumps({
            "status": "validated",
            "path": path,
            "message": "Edit validated — old_text found in file. Recorded in plan.",
        })

    if tool_name == "finish_plan":
        # This is handled by the agent loop, not here
        return json.dumps({"status": "plan_received"})

    return json.dumps({"error": f"Unknown tool: {tool_name}"})


def _summarise_args(arguments: dict) -> str:
    """Create a short string summarizing tool arguments (for logging)."""
    parts = []
    for k, v in arguments.items():
        if isinstance(v, str) and len(v) > 60:
            parts.append(f"{k}='{v[:57]}...'")
        else:
            parts.append(f"{k}={v!r}")
    return ", ".join(parts)


"""
Test execution module for ARAP worker.
Supports SKIP, EXISTING, and NEW test modes.
"""
import os
import subprocess
import tempfile
import time

from openai import OpenAI

from backend.config import settings

_TEST_TEMPLATES = {
    "python": ("tests/test_arap_generated.py", "pytest"),
    "nodejs": ("tests/arap_generated.test.js", "npm test"),
    "java": ("src/test/java/ArapGeneratedTest.java", "mvn test"),
    "kotlin": ("src/test/kotlin/ArapGeneratedTest.kt", "gradle test"),
    "go": ("arap_generated_test.go", "go test ./..."),
    "rust": ("tests/arap_generated.rs", "cargo test"),
}


def run_command(command: str, cwd: str, publish_log, timeout: int = 600) -> tuple[bool, int]:
    """Run command, stream output via publish_log, return (passed, exit_code)."""
    publish_log("INFO", f"$ {command}")
    try:
        process = subprocess.Popen(
            command,
            shell=True,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        # Stream stdout and stderr
        import threading

        def stream(pipe, level):
            for line in iter(pipe.readline, ""):
                stripped = line.rstrip()
                if stripped:
                    publish_log(level, stripped)
            pipe.close()

        t_out = threading.Thread(target=stream, args=(process.stdout, "STDOUT"), daemon=True)
        t_err = threading.Thread(target=stream, args=(process.stderr, "STDERR"), daemon=True)
        t_out.start()
        t_err.start()

        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            publish_log("ERROR", f"Command timed out after {timeout}s")
            return False, -1

        t_out.join(timeout=5)
        t_err.join(timeout=5)

        passed = process.returncode == 0
        publish_log("INFO", f"Exit code: {process.returncode}")
        return passed, process.returncode

    except Exception as e:
        publish_log("ERROR", f"Command execution error: {e}")
        return False, -1


def generate_test_file(plan_dict: dict, repo_analysis: dict) -> tuple[str, str]:
    """
    Use Azure OpenAI to generate a test file.
    Returns (file_path, content) based on language.
    """
    language = repo_analysis.get("primary_language", "python")
    file_path, _ = _TEST_TEMPLATES.get(language, ("tests/test_arap_generated.py", "pytest"))

    steps_summary = "\n".join(
        f"- {s.get('action')} {s.get('file_path')}: {s.get('description')}"
        for s in plan_dict.get("steps", [])
    )

    client = OpenAI(
        api_key=settings.openai_api_key,
        base_url=settings.openai_api_base,
    )

    prompt = f"""Generate a test file in {language} that validates the following code changes:

{steps_summary}

Requirements:
- Use the standard test framework for {language}
- Write at least 3 meaningful test cases
- Tests should be runnable without external dependencies
- Output ONLY the raw file content, no markdown fences"""

    response = client.chat.completions.create(
        model=settings.openai_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1,
        max_tokens=2048,
    )
    content = response.choices[0].message.content.strip()
    # Strip markdown fences if present
    if content.startswith("```"):
        lines = content.splitlines()
        content = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])

    return file_path, content


def run_tests(
    workspace_dir: str,
    test_mode: str,
    test_command: str | None,
    plan_dict: dict,
    repo_analysis: dict,
    publish_log,
) -> bool:
    """
    Execute tests based on test_mode (NEW/EXISTING/SKIP).
    Returns True if passed, False if failed.
    """
    if test_mode == "SKIP":
        publish_log("INFO", "Test mode SKIP — skipping tests")
        return True

    if test_mode == "EXISTING":
        if not test_command:
            publish_log("WARN", "No test command detected — skipping tests")
            return True
        publish_log("INFO", f"Running existing tests: {test_command}")
        passed, _ = run_command(test_command, workspace_dir, publish_log, timeout=600)
        return passed

    if test_mode == "NEW":
        publish_log("INFO", "Generating new test file via AI...")
        try:
            file_path, content = generate_test_file(plan_dict, repo_analysis)
        except Exception as e:
            publish_log("ERROR", f"Test generation failed: {e}")
            return False

        full_path = os.path.join(workspace_dir, file_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)
        publish_log("INFO", f"Generated test file: {file_path}")

        language = repo_analysis.get("primary_language", "python")
        _, run_cmd = _TEST_TEMPLATES.get(language, ("", "pytest"))
        publish_log("INFO", f"Running generated tests: {run_cmd}")
        passed, _ = run_command(run_cmd, workspace_dir, publish_log, timeout=600)
        return passed

    publish_log("WARN", f"Unknown test_mode '{test_mode}' — skipping")
    return True

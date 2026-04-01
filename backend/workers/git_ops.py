"""
Git operations module for ARAP worker.
Handles clone, branch setup, commit, and push operations.
"""
import os
import re
import shutil
import subprocess


def run_git(args: list[str], cwd: str, timeout: int = 300, env: dict = None) -> tuple[int, str, str]:
    """Run git command, return (exit_code, stdout, stderr)"""
    result = subprocess.run(
        ["git"] + args,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env or os.environ.copy(),
    )
    return result.returncode, result.stdout, result.stderr


def redact_pat(text: str, pat: str) -> str:
    """Replace PAT token with *** in any string"""
    if not pat:
        return text
    return text.replace(pat, "***")


def clone_repo(workspace_dir: str, repo_url: str, branch: str, pat: str, publish_log) -> None:
    """
    Clone repo with PAT injected into URL.
    Validates .git dir exists after clone, logs file count and size.
    """
    # Inject PAT into URL: https://pat:<token>@dev.azure.com/...
    if "://" in repo_url:
        scheme, rest = repo_url.split("://", 1)
        url_with_pat = f"{scheme}://pat:{pat}@{rest}"
    else:
        url_with_pat = repo_url

    publish_log("INFO", f"Cloning branch '{branch}' from {redact_pat(url_with_pat, pat)}")

    # Use parent dir as cwd, clone into workspace_dir
    parent_dir = os.path.dirname(workspace_dir)
    target_name = os.path.basename(workspace_dir)

    # Remove existing dir if present
    if os.path.exists(workspace_dir):
        shutil.rmtree(workspace_dir)

    code, stdout, stderr = run_git(
        ["clone", "--depth", "1", "--single-branch", "-b", branch, url_with_pat, target_name],
        cwd=parent_dir,
        timeout=300,
    )

    # Redact PAT from any output before logging
    safe_stdout = redact_pat(stdout, pat)
    safe_stderr = redact_pat(stderr, pat)

    if safe_stdout.strip():
        publish_log("INFO", safe_stdout.strip())
    if safe_stderr.strip():
        publish_log("INFO", safe_stderr.strip())

    if code != 0:
        raise RuntimeError(f"git clone failed (exit {code}): {safe_stderr.strip()}")

    git_dir = os.path.join(workspace_dir, ".git")
    if not os.path.isdir(git_dir):
        raise RuntimeError("Clone succeeded but .git directory not found")

    # Log file count and size
    file_count = 0
    total_size = 0
    for root, dirs, files in os.walk(workspace_dir):
        dirs[:] = [d for d in dirs if d != ".git"]
        for f in files:
            fp = os.path.join(root, f)
            try:
                total_size += os.path.getsize(fp)
                file_count += 1
            except OSError:
                pass

    publish_log("INFO", f"Clone complete: {file_count} files, {total_size // 1024} KB")


def setup_branch(workspace_dir: str, job_id: str, user_name: str, email: str, publish_log) -> str:
    """
    Configure git identity and create feature branch.
    Returns feature branch name.
    """
    feature_branch = f"feature/arap-{job_id[:8]}"

    # Mark workspace as safe for git — required when the directory is volume-mounted
    # from a host with different file ownership (Git >= 2.35.2 safe.directory check).
    run_git(["config", "--global", "safe.directory", workspace_dir], cwd="/tmp")
    # Also allow all directories as a blanket fallback
    run_git(["config", "--global", "--add", "safe.directory", "*"], cwd="/tmp")

    for args, desc in [
        (["config", "user.name", user_name], f"Set user.name to '{user_name}'"),
        (["config", "user.email", email], f"Set user.email to '{email}'"),
    ]:
        code, stdout, stderr = run_git(args, cwd=workspace_dir)
        if code != 0:
            raise RuntimeError(f"git config failed: {stderr.strip()}")
        publish_log("INFO", desc)

    code, stdout, stderr = run_git(["checkout", "-b", feature_branch], cwd=workspace_dir)
    if code != 0:
        raise RuntimeError(f"git checkout -b failed: {stderr.strip()}")

    publish_log("INFO", f"Created branch: {feature_branch}")
    return feature_branch


def commit_and_push(
    workspace_dir: str,
    repo_url: str,
    branch: str,
    pat: str,
    commit_message: str,
    publish_log,
) -> str:
    """
    Stage all changes, commit, push to remote, and clean up PAT from remote URL.
    Returns commit SHA.
    """
    # Inject PAT into URL
    if "://" in repo_url:
        scheme, rest = repo_url.split("://", 1)
        url_with_pat = f"{scheme}://pat:{pat}@{rest}"
    else:
        url_with_pat = repo_url

    steps = [
        (["add", "."], "Staged all changes"),
        (["status", "--short"], None),  # log only
    ]

    for args, msg in steps:
        code, stdout, stderr = run_git(args, cwd=workspace_dir)
        if code != 0:
            raise RuntimeError(f"git {args[0]} failed: {stderr.strip()}")
        if msg:
            publish_log("INFO", msg)
        if stdout.strip() and args[0] == "status":
            publish_log("INFO", f"Staged files:\n{stdout.strip()}")

    # Commit
    code, stdout, stderr = run_git(["commit", "-m", commit_message], cwd=workspace_dir)
    if code != 0:
        raise RuntimeError(f"git commit failed: {stderr.strip()}")
    publish_log("INFO", f"Committed: {commit_message}")

    # Set remote URL with PAT
    code, _, stderr = run_git(["remote", "set-url", "origin", url_with_pat], cwd=workspace_dir)
    if code != 0:
        raise RuntimeError(f"git remote set-url failed: {redact_pat(stderr.strip(), pat)}")

    # Push
    code, stdout, stderr = run_git(["push", "origin", branch], cwd=workspace_dir, timeout=300)
    safe_out = redact_pat(stdout, pat)
    safe_err = redact_pat(stderr, pat)
    if safe_out.strip():
        publish_log("INFO", safe_out.strip())
    if safe_err.strip():
        publish_log("INFO", safe_err.strip())

    if code != 0:
        raise RuntimeError(f"git push failed (exit {code}): {safe_err.strip()}")

    # Clean up PAT from remote URL
    run_git(["remote", "set-url", "origin", repo_url], cwd=workspace_dir)

    # Get commit SHA
    code, sha, _ = run_git(["rev-parse", "HEAD"], cwd=workspace_dir)
    commit_sha = sha.strip() if code == 0 else "unknown"
    publish_log("INFO", f"Push complete. Commit SHA: {commit_sha}")
    return commit_sha

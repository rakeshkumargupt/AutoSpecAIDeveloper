"""
ARAP Worker - Main job processing loop.
Consumes jobs from IBM MQ and executes the 10-step pipeline.

State updates are written back to the backend via its internal HTTP API so that
the frontend always reflects the correct job status.  Approval is also polled
over HTTP, which removes the dependency on per-job MQ queues that must be
pre-defined before they can be opened.
"""
import asyncio
import logging
import signal
import threading
import time
from datetime import datetime, timezone

import httpx

from backend.workers.git_ops import clone_repo, setup_branch, commit_and_push
from backend.workers.repo_analyzer import analyze_repo
from backend.workers.ai_planner import generate_plan
from backend.workers.code_modifier import apply_plan
from backend.workers.test_runner import run_tests
from backend.workers.pr_creator import create_pull_request
from backend.workers.sandbox import SandboxManager, create_workspace, cleanup_workspace
from backend.services.mq_manager import get_mq_manager, MQManagerError
from backend.config import settings

logger = logging.getLogger(__name__)

# Internal HTTP client (shared, no timeout on individual calls; set per-request)
_http = httpx.Client(base_url=settings.backend_internal_url, timeout=10.0)


def _post_status(job_id: str, payload: dict, retries: int = 3) -> None:
    """POST a status update to the backend internal API (best-effort, with retry)."""
    for attempt in range(1, retries + 1):
        try:
            resp = _http.post(f"/api/internal/jobs/{job_id}/status", json=payload)
            resp.raise_for_status()
            return
        except Exception as exc:
            logger.warning(f"[{job_id}] Status POST attempt {attempt}/{retries} failed: {exc}")
            if attempt < retries:
                time.sleep(0.5 * attempt)


def _get_status(job_id: str) -> dict | None:
    """GET current job status from the backend internal API. Returns dict with status + task_description."""
    try:
        resp = _http.get(f"/api/internal/jobs/{job_id}/status")
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:
        logger.warning(f"[{job_id}] Status GET failed: {exc}")
        return None


class JobProcessor:
    def __init__(self, job_data: dict):
        self.job_data = job_data
        self.job_id = job_data["job_id"]
        self.mq = get_mq_manager()
        self.sandbox = SandboxManager()
        self.workspace_dir = None
        self.container = None
        self.feature_branch = None

    def log(self, level: str, message: str, step: int = None):
        """Publish log to MQ topic."""
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": level,
            "message": message,
            "step": step,
        }
        try:
            self.mq.publish_log(self.job_id, entry)
        except Exception:
            logger.warning(f"Failed to publish log: {message}")
        logger.info(f"[{self.job_id}] [{level}] {message}")

    def update_state(
        self,
        status: str,
        step: int = None,
        step_status: str = None,
        **kwargs,
    ):
        """
        Update job state in the backend job store (via internal HTTP API).
        Also publishes to the MQ state topic for real-time SSE consumers.
        """
        payload: dict = {"status": status}
        if step is not None:
            payload["step_number"] = step
            payload["step_status"] = step_status or "running"
            payload["current_step"] = step
        payload.update(kwargs)

        # Write to job store via HTTP (primary — ensures frontend sees the change)
        _post_status(self.job_id, payload)

        # Best-effort MQ topic publish (for SSE log streaming consumers)
        state = {
            "job_id": self.job_id,
            "status": status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **payload,
        }
        try:
            self.mq.publish_state(self.job_id, state)
        except Exception:
            pass

    def run(self):
        """Execute full 10-step pipeline."""
        try:
            self._run_pipeline()
        except Exception as e:
            logger.error(f"Job {self.job_id} failed: {e}", exc_info=True)
            self.update_state("FAILED", error_message=str(e))
            self.log("ERROR", f"Job failed: {e}")
        finally:
            self._cleanup()

    def _run_pipeline(self):
        job = self.job_data

        # Step 1: Clone
        self.update_state("CLONING", step=1, step_status="running")
        self.log("INFO", "🔄 Cloning repository...", step=1)
        self.workspace_dir = create_workspace(self.job_id)
        clone_repo(
            self.workspace_dir,
            str(job["repo_url"]),
            job["branch"],
            job["pat_token"],
            lambda l, m, s=None: self.log(l, m, s or 1),
        )
        self.update_state("BRANCH_SETUP", step=1, step_status="success")

        # Step 2: Branch setup
        self.update_state("BRANCH_SETUP", step=2, step_status="running")
        self.log("INFO", "🌿 Setting up feature branch...", step=2)
        self.feature_branch = setup_branch(
            self.workspace_dir,
            self.job_id,
            job["user_name"],
            job["email"],
            lambda l, m, s=None: self.log(l, m, s or 2),
        )
        self.update_state("REPO_ANALYSIS", step=2, step_status="success")

        # Step 3: Repo analysis
        self.update_state("REPO_ANALYSIS", step=3, step_status="running")
        self.log("INFO", "🔍 Analyzing repository...", step=3)
        repo_analysis = analyze_repo(
            self.workspace_dir,
            lambda l, m, s=None: self.log(l, m, s or 3),
        )
        self.update_state("PLAN_GENERATED", step=3, step_status="success")

        # Step 4 & 5: AI plan generation + approval loop
        # Supports multiple refinement rounds — user can request a new plan
        # with additional instructions before approving.
        current_task = job["task_description"]
        while True:
            self.update_state("PLAN_GENERATED", step=4, step_status="running")
            self.log("INFO", "🧠 Generating AI execution plan...", step=4)
            plan = generate_plan(
                self.job_id,
                current_task,
                repo_analysis,
                self.workspace_dir,
                lambda l, m, s=None: self.log(l, m, s or 4),
            )
            self.update_state("WAITING_APPROVAL", step=4, step_status="success", plan=plan)

            # Step 5: Wait for approval / rejection / refinement
            self.update_state("WAITING_APPROVAL", step=5, step_status="running")
            self.log("INFO", "⏸️ Waiting for user approval...", step=5)

            approval_info = self._poll_for_approval(
                timeout_seconds=settings.approval_timeout_minutes * 60
            )

            if approval_info is None:
                self.update_state("TIMED_OUT")
                self.log("WARN", "Approval timeout — job timed out", step=5)
                return

            approval_status = approval_info.get("status") if isinstance(approval_info, dict) else approval_info

            if approval_status == "REJECTED":
                self.update_state("REJECTED", step=5, step_status="failed")
                self.log("INFO", "Plan rejected by user", step=5)
                return

            if approval_status == "REFINING":
                # User wants a new plan with additional instructions
                current_task = approval_info.get("task_description", current_task)
                self.log("INFO", "🔄 Refining plan with additional instructions...", step=4)
                # Reset step 4 so UI shows it running again
                self.update_state("PLAN_GENERATED", step=4, step_status="running")
                continue  # Loop back to regenerate plan

            # APPROVED — proceed
            break

        self.update_state("CODE_MODIFICATION", step=5, step_status="success")
        self.log("INFO", "✅ Plan approved — applying changes...", step=5)

        # Step 6: Code modification
        self.update_state("CODE_MODIFICATION", step=6, step_status="running")
        self.log("INFO", "✏️ Applying code changes...", step=6)
        apply_plan(
            self.workspace_dir,
            plan,
            lambda l, m, s=None: self.log(l, m, s or 6),
        )
        self.update_state("TEST_EXECUTION", step=6, step_status="success")

        # Step 7: Test execution
        self.update_state("TEST_EXECUTION", step=7, step_status="running")
        self.log("INFO", f"🧪 Running tests (mode: {job['test_mode']})...", step=7)
        passed = run_tests(
            self.workspace_dir,
            job["test_mode"],
            repo_analysis.get("test_command"),
            plan,
            repo_analysis,
            lambda l, m, s=None: self.log(l, m, s or 7),
        )
        if not passed:
            self.update_state("TEST_FAILED", step=7, step_status="failed")
            self.log("ERROR", "Tests failed", step=7)
            return
        self.update_state("COMMIT_PUSH", step=7, step_status="success")

        # Step 8: Commit & push
        self.update_state("COMMIT_PUSH", step=8, step_status="running")
        self.log("INFO", "📦 Committing and pushing changes...", step=8)
        commit_sha = commit_and_push(
            self.workspace_dir,
            str(job["repo_url"]),
            self.feature_branch,
            job["pat_token"],
            job["commit_message"],
            lambda l, m, s=None: self.log(l, m, s or 8),
        )
        self.update_state("PR_CREATED", step=8, step_status="success")

        # Step 9: Create PR
        self.update_state("PR_CREATED", step=9, step_status="running")
        self.log("INFO", "🔀 Creating Pull Request...", step=9)
        pr_url = asyncio.run(
            create_pull_request(
                str(job["repo_url"]),
                job["pat_token"],
                self.feature_branch,
                job["branch"],
                job["commit_message"],
                plan,
                lambda l, m, s=None: self.log(l, m, s or 9),
            )
        )
        self.update_state("COMPLETED", step=9, step_status="success", pr_url=pr_url)

        # Step 10: Complete
        self.update_state("COMPLETED", step=10, step_status="success", pr_url=pr_url)
        self.log("INFO", f"✅ Job completed! PR: {pr_url}", step=10)

    def _poll_for_approval(self, timeout_seconds: int = 1800) -> dict | None:
        """
        Poll the backend job status until the user approves, rejects, or requests
        a plan refinement, or until timeout_seconds elapses.

        Returns a dict:
            {"status": "APPROVED"}
            {"status": "REJECTED"}
            {"status": "REFINING", "task_description": "...updated..."}
            None  — timeout reached
        """
        terminal_approval = {"APPROVED", "REJECTED", "CANCELLED", "TIMED_OUT", "REFINING"}
        deadline = time.monotonic() + timeout_seconds
        poll_interval = 5  # seconds

        while time.monotonic() < deadline:
            info = _get_status(self.job_id)
            if info is None:
                time.sleep(poll_interval)
                continue
            status = info.get("status")
            if status in terminal_approval:
                return info
            if status not in (None, "WAITING_APPROVAL"):
                logger.warning(
                    f"[{self.job_id}] Unexpected status during approval wait: {status}"
                )
                return info
            time.sleep(poll_interval)

        return None  # timeout

    def _cleanup(self):
        """Clean up workspace and container."""
        try:
            if self.workspace_dir:
                cleanup_workspace(self.job_id)
        except Exception as e:
            logger.warning(f"Cleanup error: {e}")


def main():
    """Main worker loop — consume jobs from IBM MQ."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger.info("🚀 ARAP Worker starting...")

    mq = get_mq_manager()
    running = True

    def handle_signal(sig, frame):
        nonlocal running
        logger.info("Shutdown signal received")
        running = False

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    logger.info(f"Listening on queue: {settings.ibm_mq_job_queue}")

    while running:
        try:
            job_data = mq.get_job(timeout_ms=5000)
            if job_data:
                logger.info(f"Processing job: {job_data.get('job_id')}")
                processor = JobProcessor(job_data)
                t = threading.Thread(target=processor.run, daemon=True)
                t.start()
            else:
                time.sleep(0.1)
        except MQManagerError as e:
            logger.error(f"MQ error: {e}")
            time.sleep(5)
        except Exception as e:
            logger.error(f"Worker error: {e}", exc_info=True)
            time.sleep(1)

    logger.info("Worker stopped")


if __name__ == "__main__":
    main()

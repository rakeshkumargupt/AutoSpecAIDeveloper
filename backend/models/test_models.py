"""
Quick validation tests for Pydantic models.
"""

from datetime import datetime

from backend.models import (
    ApprovalRequest,
    JobCreate,
    JobResponse,
    JobStatus,
    LogEntry,
    Plan,
    PlanStep,
    RepoAnalysis,
    StepInfo,
)


def test_job_create_validation():
    """Test JobCreate model with valid data."""
    job = JobCreate(
        user_name="John Doe",
        email="john.doe@example.com",
        repo_url="https://dev.azure.com/org/project/_git/repo",
        branch="main",
        task_description="Add a new feature to the authentication module",
        test_mode="EXISTING",
        commit_message="feat: add authentication feature",
        pat_token="my-secret-pat-token",
    )
    assert job.user_name == "John Doe"
    assert job.test_mode == "EXISTING"
    print("✓ JobCreate validation passed")


def test_job_status_enum():
    """Test JobStatus enum values."""
    assert JobStatus.CREATED == "CREATED"
    assert JobStatus.COMPLETED == "COMPLETED"
    assert JobStatus.FAILED == "FAILED"
    print("✓ JobStatus enum passed")


def test_step_info():
    """Test StepInfo model."""
    step = StepInfo(
        step_number=1,
        label="Cloning Repository",
        status="running",
        started_at=datetime.now(),
    )
    assert step.step_number == 1
    assert step.status == "running"
    print("✓ StepInfo validation passed")


def test_job_response():
    """Test JobResponse model."""
    response = JobResponse(
        job_id="job_123",
        status=JobStatus.CREATED,
        current_step=1,
        steps=[
            StepInfo(
                step_number=1,
                label="Cloning Repository",
                status="pending",
            )
        ],
        created_at=datetime.now(),
        updated_at=datetime.now(),
        repo_url="https://dev.azure.com/org/project/_git/repo",
        branch="main",
        feature_branch=None,
        pr_url=None,
        error_message=None,
    )
    assert response.job_id == "job_123"
    assert response.status == JobStatus.CREATED
    print("✓ JobResponse validation passed")


def test_plan_step():
    """Test PlanStep model."""
    step = PlanStep(
        step_id=1,
        file_path="src/auth.py",
        action="MODIFY",
        description="Add new authentication method",
        diff="+ def new_auth(): pass",
        reasoning="Required for OAuth support",
    )
    assert step.action == "MODIFY"
    assert step.file_path == "src/auth.py"
    print("✓ PlanStep validation passed")


def test_plan():
    """Test Plan model."""
    plan = Plan(
        job_id="job_123",
        summary="Add OAuth authentication",
        steps=[
            PlanStep(
                step_id=1,
                file_path="src/auth.py",
                action="CREATE",
                description="Create auth module",
                content="def authenticate(): pass",
            )
        ],
        estimated_files_changed=1,
        languages_detected=["python"],
        risk_level="low",
        generated_at=datetime.now(),
    )
    assert plan.risk_level == "low"
    assert len(plan.steps) == 1
    print("✓ Plan validation passed")


def test_approval_request():
    """Test ApprovalRequest model."""
    approval = ApprovalRequest(approved=True, feedback=None)
    assert approval.approved is True

    rejection = ApprovalRequest(approved=False, feedback="Needs more tests")
    assert rejection.approved is False
    assert rejection.feedback == "Needs more tests"
    print("✓ ApprovalRequest validation passed")


def test_repo_analysis():
    """Test RepoAnalysis model."""
    analysis = RepoAnalysis(
        primary_language="python",
        build_tool="pip",
        test_framework="pytest",
        test_command="pytest",
        file_count=42,
        total_size_bytes=1024000,
        key_files=["setup.py", "requirements.txt"],
        directory_tree="src/\n  main.py\n  utils.py",
        detected_markers={"requirements.txt": True, "setup.py": True},
    )
    assert analysis.primary_language == "python"
    assert analysis.file_count == 42
    print("✓ RepoAnalysis validation passed")


def test_log_entry():
    """Test LogEntry model."""
    log = LogEntry(
        timestamp=datetime.now(),
        level="INFO",
        message="Starting repository clone",
        step=1,
    )
    assert log.level == "INFO"
    assert log.step == 1
    print("✓ LogEntry validation passed")


if __name__ == "__main__":
    test_job_create_validation()
    test_job_status_enum()
    test_step_info()
    test_job_response()
    test_plan_step()
    test_plan()
    test_approval_request()
    test_repo_analysis()
    test_log_entry()
    print("\n✅ All model validation tests passed!")

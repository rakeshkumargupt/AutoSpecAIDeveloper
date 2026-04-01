# 12 — Test Execution Spec

> Step 7 of the pipeline. Runs tests based on user's selected test mode.

---

## Test Modes

| Mode       | Behavior                                                |
|------------|---------------------------------------------------------|
| `NEW`      | AI generates new test files → run them                  |
| `EXISTING` | Auto-detect test runner → run existing project tests    |
| `SKIP`     | Skip testing entirely → proceed to commit               |

---

## Mode: SKIP

```python
if test_mode == "SKIP":
    publish_log("INFO", "Test mode: SKIP — skipping test execution")
    update_step(step=7, status="skipped")
    # Proceed to step 8
```

---

## Mode: EXISTING

### Step 1: Detect Test Runner

Use the `RepoAnalysis.test_command` from step 3.

| Language | Test Command       | Detect Via                    |
|----------|--------------------|-------------------------------|
| Python   | `pytest`           | `requirements.txt`, `pyproject.toml` |
| Node.js  | `npm test`         | `package.json` scripts.test   |
| Java     | `mvn test`         | `pom.xml`                     |
| Java     | `gradle test`      | `build.gradle`                |
| C#       | `dotnet test`      | `*.csproj`                    |
| Go       | `go test ./...`    | `go.mod`                      |

### Step 2: Execute Tests

```python
def run_existing_tests(workspace_dir: str, test_command: str, publish_log) -> tuple[bool, str]:
    publish_log("INFO", f"Running: {test_command}")

    process = subprocess.Popen(
        test_command.split(),
        cwd=workspace_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    # Stream output in real-time
    for line in iter(process.stdout.readline, ""):
        publish_log("STDOUT", line.rstrip())

    for line in iter(process.stderr.readline, ""):
        publish_log("STDERR", line.rstrip())

    exit_code = process.wait(timeout=600)  # 10 min timeout

    passed = exit_code == 0
    return passed, f"Exit code: {exit_code}"
```

### Step 3: Handle Results

| Result  | Action                                  |
|---------|-----------------------------------------|
| Pass    | Proceed to step 8 (commit)              |
| Fail    | Set status → `TEST_FAILED`, stop        |
| Timeout | Set status → `FAILED`, stop             |
| Error   | Set status → `FAILED`, log details      |

---

## Mode: NEW

### Step 1: Generate Tests via AI

```python
def generate_tests(client, plan: Plan, repo_analysis: RepoAnalysis) -> str:
    prompt = f"""
    Generate test cases for the following code changes:

    ## Changes Made
    {json.dumps([s.dict() for s in plan.steps], indent=2)}

    ## Language: {repo_analysis.primary_language}
    ## Test Framework: {repo_analysis.test_framework}

    Generate a single test file with comprehensive tests.
    Use the project's existing test framework ({repo_analysis.test_framework}).
    Output ONLY the test file content, no explanations.
    """

    response = client.chat.completions.create(
        model=settings.azure_openai_deployment,
        messages=[
            {"role": "system", "content": "You are a test engineer. Write thorough, runnable tests."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.1,
        max_tokens=8000,
    )

    return response.choices[0].message.content
```

### Step 2: Write Test File

| Language | Test File Path                          |
|----------|-----------------------------------------|
| Python   | `tests/test_arap_generated.py`          |
| Node.js  | `tests/arap-generated.test.js`          |
| Java     | `src/test/java/ArapGeneratedTest.java`  |

### Step 3: Run Generated Tests

Same execution flow as `EXISTING` mode using the test command.

---

## Test Output Parsing

### Python (pytest)
```
Look for: "X passed", "X failed", "X error"
Success: exit code 0
```

### Node.js (jest/npm test)
```
Look for: "Tests: X passed, X failed"
Success: exit code 0
```

### Java (maven)
```
Look for: "Tests run: X, Failures: X, Errors: X"
Success: exit code 0
```

---

## Timeout Configuration

| Language | Default Timeout | Max Timeout |
|----------|----------------|-------------|
| Python   | 5 min          | 10 min      |
| Node.js  | 5 min          | 10 min      |
| Java     | 10 min         | 20 min      |
| Go       | 5 min          | 10 min      |

---

## Logging

```
[INFO] Test mode: EXISTING
[INFO] Detected test command: pytest
[INFO] Running: pytest
[STDOUT] ============================= test session starts =============================
[STDOUT] collected 12 items
[STDOUT] tests/test_api.py ........ [67%]
[STDOUT] tests/test_models.py .... [100%]
[STDOUT] ============================== 12 passed in 3.45s =============================
[INFO] Tests PASSED (12 passed, 0 failed)
```

## Acceptance Criteria

- [ ] SKIP mode bypasses testing entirely
- [ ] EXISTING mode detects and runs correct test command
- [ ] NEW mode generates and runs AI-created tests
- [ ] Test stdout/stderr streamed to terminal in real-time
- [ ] Pass → proceed; Fail → TEST_FAILED status
- [ ] Timeout kills test process cleanly
- [ ] Generated test files use correct framework conventions


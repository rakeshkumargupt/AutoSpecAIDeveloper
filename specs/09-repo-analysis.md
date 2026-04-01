# 09 — Repository Analysis Spec

> Step 3 of the pipeline. Analyzes cloned repo to detect language, build tool, tests, and structure.

---

## Purpose

Provide the AI planner with structured context about the repository so it can generate an accurate execution plan.

## Detection Logic

### Language Detection (Priority Order)

```python
LANGUAGE_MARKERS = [
    # (marker_file, language, build_tool, test_framework, test_command)
    ("pom.xml",           "java",    "maven",   "junit",   "mvn test"),
    ("build.gradle",      "java",    "gradle",  "junit",   "gradle test"),
    ("build.gradle.kts",  "kotlin",  "gradle",  "junit",   "gradle test"),
    ("package.json",      "nodejs",  "npm",     "jest",    "npm test"),
    ("requirements.txt",  "python",  "pip",     "pytest",  "pytest"),
    ("pyproject.toml",    "python",  "poetry",  "pytest",  "pytest"),
    ("setup.py",          "python",  "setuptools","pytest", "pytest"),
    ("go.mod",            "go",      "go",      "go-test", "go test ./..."),
    ("Cargo.toml",        "rust",    "cargo",   "cargo",   "cargo test"),
    ("*.csproj",          "csharp",  "dotnet",  "xunit",   "dotnet test"),
    ("*.sln",             "csharp",  "dotnet",  "xunit",   "dotnet test"),
]
```

### Detection Algorithm

```python
def analyze_repo(workspace_dir: str) -> RepoAnalysis:
    # 1. Walk root directory for marker files
    markers_found = {}
    for marker, lang, build, test_fw, test_cmd in LANGUAGE_MARKERS:
        if marker.startswith("*"):
            found = any(f.endswith(marker[1:]) for f in os.listdir(workspace_dir))
        else:
            found = os.path.exists(os.path.join(workspace_dir, marker))
        markers_found[marker] = found

    # 2. Pick first matching marker (priority order)
    primary_language = None
    for marker, lang, build, test_fw, test_cmd in LANGUAGE_MARKERS:
        if markers_found.get(marker):
            primary_language = lang
            build_tool = build
            test_framework = test_fw
            test_command = test_cmd
            break

    # 3. Generate directory tree (max depth 3, max 200 entries)
    directory_tree = generate_tree(workspace_dir, max_depth=3, max_entries=200)

    # 4. Count files and size
    file_count, total_size = count_files(workspace_dir)

    # 5. Identify key files for AI context
    key_files = identify_key_files(workspace_dir, primary_language)

    return RepoAnalysis(...)
```

### Key File Identification

Files the AI should read to understand the project:

| Language | Key Files                                                  |
|----------|------------------------------------------------------------|
| Python   | `setup.py`, `pyproject.toml`, `requirements.txt`, `README.md`, `src/**/__init__.py` |
| Node.js  | `package.json`, `tsconfig.json`, `README.md`, `src/index.*` |
| Java     | `pom.xml` or `build.gradle`, `README.md`, `src/main/**/*.java` (entry points) |
| C#       | `*.csproj`, `Program.cs`, `Startup.cs`, `README.md`       |
| Go       | `go.mod`, `main.go`, `README.md`                          |

### Directory Tree Generation

```
project/
├── src/
│   ├── main/
│   │   └── java/
│   │       └── com/example/
│   │           ├── App.java
│   │           └── Service.java
│   └── test/
│       └── java/
│           └── com/example/
│               └── AppTest.java
├── pom.xml
└── README.md
```

**Limits:**
- Max depth: 3 levels
- Max entries: 200 files/dirs
- Exclude: `.git/`, `node_modules/`, `__pycache__/`, `.venv/`, `target/`, `build/`, `dist/`, `bin/`, `obj/`

---

## Output: RepoAnalysis

```json
{
  "primary_language": "python",
  "build_tool": "pip",
  "test_framework": "pytest",
  "test_command": "pytest",
  "file_count": 245,
  "total_size_bytes": 3355443,
  "key_files": [
    "requirements.txt",
    "README.md",
    "src/main.py",
    "src/api/routes.py"
  ],
  "directory_tree": "project/\n├── src/\n│   ├── main.py\n...",
  "detected_markers": {
    "pom.xml": false,
    "package.json": false,
    "requirements.txt": true,
    "pyproject.toml": false
  }
}
```

## Logging

During analysis, log:
- `[INFO] Analyzing repository structure...`
- `[INFO] Detected language: Python (pip, pytest)`
- `[INFO] Found 245 files (3.2 MB)`
- `[INFO] Key files: requirements.txt, README.md, src/main.py`
- `[INFO] Repository analysis complete`

## Edge Cases

| Case                        | Handling                              |
|-----------------------------|---------------------------------------|
| No marker files found       | Set language="unknown", warn user     |
| Multiple markers (e.g. monorepo) | Use first match (priority order) |
| Empty repository            | FAILED with "Repository is empty"     |
| Very large repo (>500MB)    | Warn but continue                     |
| Binary files                | Exclude from file count/key files     |

## Acceptance Criteria

- [ ] Correctly detects Python, Node.js, Java, C#, Go projects
- [ ] Directory tree respects depth/entry limits
- [ ] Excluded directories are filtered out
- [ ] Key files correctly identified per language
- [ ] Unknown repos handled gracefully
- [ ] Analysis completes within 10 seconds for repos < 1000 files


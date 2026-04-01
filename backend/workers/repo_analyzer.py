"""
Repository analysis module for ARAP worker.
Detects language, build tool, test framework, and generates directory tree.
"""
import os

LANGUAGE_MARKERS = [
    ("pom.xml",          "java",   "maven",      "junit",   "mvn test"),
    ("build.gradle",     "java",   "gradle",     "junit",   "gradle test"),
    ("build.gradle.kts", "kotlin", "gradle",     "junit",   "gradle test"),
    ("package.json",     "nodejs", "npm",        "jest",    "npm test"),
    ("requirements.txt", "python", "pip",        "pytest",  "pytest"),
    ("pyproject.toml",   "python", "poetry",     "pytest",  "pytest"),
    ("setup.py",         "python", "setuptools", "pytest",  "pytest"),
    ("go.mod",           "go",     "go",         "go-test", "go test ./..."),
    ("Cargo.toml",       "rust",   "cargo",      "cargo",   "cargo test"),
]

EXCLUDE_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "target",
    "build", "dist", "bin", "obj", ".next",
}

# Key files to include in AI context per language
_LANGUAGE_KEY_FILES = {
    "java": ["pom.xml", "build.gradle", "README.md", "src/main/java", "src/test/java"],
    "kotlin": ["build.gradle.kts", "README.md", "src/main/kotlin"],
    "nodejs": ["package.json", "package-lock.json", "README.md", "src/index.js", "index.js"],
    "python": ["requirements.txt", "pyproject.toml", "setup.py", "README.md", "main.py", "app.py"],
    "go": ["go.mod", "go.sum", "README.md", "main.go"],
    "rust": ["Cargo.toml", "Cargo.lock", "README.md", "src/main.rs", "src/lib.rs"],
}


def generate_tree(workspace_dir: str, max_depth: int = 3, max_entries: int = 200) -> str:
    """Generate directory tree string, respecting EXCLUDE_DIRS."""
    lines = []
    entry_count = 0

    def _walk(path: str, prefix: str, depth: int):
        nonlocal entry_count
        if depth > max_depth or entry_count >= max_entries:
            return
        try:
            entries = sorted(os.listdir(path))
        except PermissionError:
            return

        entries = [e for e in entries if e not in EXCLUDE_DIRS]
        for i, entry in enumerate(entries):
            if entry_count >= max_entries:
                lines.append(f"{prefix}... (truncated)")
                return
            connector = "└── " if i == len(entries) - 1 else "├── "
            full_path = os.path.join(path, entry)
            lines.append(f"{prefix}{connector}{entry}")
            entry_count += 1
            if os.path.isdir(full_path):
                extension = "    " if i == len(entries) - 1 else "│   "
                _walk(full_path, prefix + extension, depth + 1)

    lines.append(os.path.basename(workspace_dir) + "/")
    _walk(workspace_dir, "", 1)
    return "\n".join(lines)


def count_files_and_size(workspace_dir: str) -> tuple[int, int]:
    """Return (file_count, total_size_bytes), excluding EXCLUDE_DIRS."""
    file_count = 0
    total_size = 0
    for root, dirs, files in os.walk(workspace_dir):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for f in files:
            fp = os.path.join(root, f)
            try:
                total_size += os.path.getsize(fp)
                file_count += 1
            except OSError:
                pass
    return file_count, total_size


def identify_key_files(workspace_dir: str, language: str) -> list[str]:
    """Return list of important files for AI context based on language."""
    candidates = _LANGUAGE_KEY_FILES.get(language, ["README.md"])
    found = []
    for candidate in candidates:
        full = os.path.join(workspace_dir, candidate)
        if os.path.isfile(full):
            found.append(candidate)
        elif os.path.isdir(full):
            # Include up to 5 source files from the directory
            for root, dirs, files in os.walk(full):
                dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
                for f in files:
                    rel = os.path.relpath(os.path.join(root, f), workspace_dir)
                    found.append(rel)
                    if len(found) >= 20:
                        break
                if len(found) >= 20:
                    break

    # Always try to include README
    readme = os.path.join(workspace_dir, "README.md")
    if os.path.isfile(readme) and "README.md" not in found:
        found.insert(0, "README.md")

    return found[:20]


def analyze_repo(workspace_dir: str, publish_log) -> dict:
    """
    Full analysis returning dict matching RepoAnalysis model.
    """
    detected_markers: dict[str, bool] = {}
    primary_language = "unknown"
    build_tool = None
    test_framework = None
    test_command = None

    for marker, lang, build, test_fw, test_cmd in LANGUAGE_MARKERS:
        exists = os.path.isfile(os.path.join(workspace_dir, marker))
        detected_markers[marker] = exists
        if exists and primary_language == "unknown":
            primary_language = lang
            build_tool = build
            test_framework = test_fw
            test_command = test_cmd

    file_count, total_size = count_files_and_size(workspace_dir)
    key_files = identify_key_files(workspace_dir, primary_language)
    directory_tree = generate_tree(workspace_dir)

    publish_log("INFO", f"Detected language: {primary_language} (build: {build_tool})")
    publish_log("INFO", f"File count: {file_count}, size: {total_size // 1024} KB")
    publish_log("INFO", f"Key files: {key_files}")

    return {
        "primary_language": primary_language,
        "build_tool": build_tool,
        "test_framework": test_framework,
        "test_command": test_command,
        "file_count": file_count,
        "total_size_bytes": total_size,
        "key_files": key_files,
        "directory_tree": directory_tree,
        "detected_markers": detected_markers,
    }

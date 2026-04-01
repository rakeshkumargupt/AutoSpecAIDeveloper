# 🚀 AI Repo Automation Platform — Requirements Document

> **Project Name:** AI Repo Automation Platform (ARAP)
> **Version:** 2.0
> **Last Updated:** 2026-03-25

---

## 🎯 Objective

Build a web-based system that allows users to input their details, a repository URL, task description, and preferences, then **automatically**:

1. Analyze the repository
2. Generate an execution plan
3. Get user approval
4. Modify code deterministically
5. Run tests (new / existing / skip)
6. Commit & push changes
7. Create a Pull Request

This system acts as a **controlled autonomous developer pipeline** with human-in-the-loop approval at every critical gate.

---

## 🧭 Core User Flow

### Flow 1 — Landing Page (Input Form)

User provides:

| Field               | Type         | Required | Notes                              |
|---------------------|--------------|----------|------------------------------------|
| User Name           | text         | ✅       | Display name for commits/PR        |
| Email               | email        | ✅       | For notifications                  |
| Repository URL      | url          | ✅       | Azure DevOps Git repo              |
| Branch Name         | text         | ✅       | Source branch to base work on      |
| Task Description    | textarea     | ✅       | What the AI should accomplish      |
| Test Mode           | select       | ✅       | `NEW` / `EXISTING` / `SKIP`       |
| Commit Message      | text         | ✅       | Used for final git commit          |
| PAT / Auth Token    | password     | ✅       | Azure DevOps Personal Access Token |

**On Submit →** Job is created, user is redirected to the **Dashboard**.

---

### Flow 2 — Dashboard (Split-Screen UI)

#### Left Panel — Execution Timeline (50% width)

A vertical stepper/timeline showing real-time job progress:

| Step | Label                    | Description                                           |
|------|--------------------------|-------------------------------------------------------|
| 1    | 🔄 Cloning Repository   | `git clone <repo>` into isolated workspace            |
| 2    | 🌿 Checking Out Branch  | `git checkout <branch>` + create feature branch       |
| 3    | 🔍 Exploring Repository | Detect language, build tool, folder structure          |
| 4    | 🧠 Generating Plan      | AI produces structured execution steps                |
| 5    | ⏸️ Awaiting Approval    | User reviews plan → Approve / Reject                  |
| 6    | ✏️ Applying Changes     | Modify / create / delete files per plan               |
| 7    | 🧪 Running Tests        | Execute tests based on selected test mode             |
| 8    | 📦 Committing & Pushing | `git add . && git commit && git push`                 |
| 9    | 🔀 Creating PR          | Azure DevOps API → Pull Request                       |
| 10   | ✅ Completed            | Summary with PR link                                  |

Each step shows: **status icon** (pending / running / success / failed), **duration**, and **expandable details**.

#### Right Panel — Terminal / Log Area (50% width)

- Live-streamed logs (xterm.js)
- Real-time stdout/stderr from worker
- **Stop / Cancel** button (kills running container)
- Scrollable, searchable output
- Color-coded log levels

---

## 🏗️ Architecture

```
┌─────────────┐     ┌──────────────┐     ┌───────┐     ┌────────┐     ┌─────────────────┐
│  Frontend   │────▶│  Backend API │────▶│IBM MQ │────▶│ Worker │────▶│ Docker Sandbox  │
│  (Next.js)  │◀────│  (FastAPI)   │◀────│ Queue │◀────│(Python)│◀────│  (Execution)    │
└─────────────┘ SSE └──────────────┘     └───────┘     └────────┘     └─────────────────┘
                                                                              │
                                                                              ▼
                                                                    ┌─────────────────┐
                                                                    │  Azure DevOps   │
                                                                    │  (Git + API)    │
                                                                    └─────────────────┘
```

### Components

| Component      | Technology    | Purpose                          |
|----------------|---------------|----------------------------------|
| Frontend       | Next.js 14+   | UI, forms, dashboard, terminal   |
| Backend API    | FastAPI       | REST endpoints, SSE streaming    |
| Queue          | IBM MQ        | Job queuing and pub/sub messaging|
| Worker         | Python        | Job execution orchestrator       |
| Sandbox        | Docker        | Isolated code execution          |
| AI Engine      | Azure OpenAI  | Plan generation, code changes    |
| Git/SCM        | Git CLI       | Clone, branch, commit, push      |
| PR Creation    | Azure DevOps REST API | Pull Request automation |

---

## ⚙️ Tech Stack

### Frontend
- **Next.js 14+** (App Router)
- **Tailwind CSS** (utility-first styling)
- **shadcn/ui** (component library)
- **xterm.js** (terminal emulation)
- **SSE** (Server-Sent Events for live logs)
- **React Hook Form + Zod** (form validation)

### Backend
- **FastAPI** (async Python API)
- **Pydantic v2** (data validation)
- **Uvicorn** (ASGI server)
- **IBM MQ** (job queue + pub/sub messaging)
- **pymqi** (Python IBM MQ client)

### Execution Layer
- **Docker** (per-job sandboxed containers)
- **Docker SDK for Python** (container management)

### AI Layer
- **Azure OpenAI** (GPT-4o / GPT-4.1)
- **Structured output** (JSON plan format)

### Git Operations
- **Git CLI** (subprocess-based, not SDK)

---

## 🔁 Job Lifecycle — State Machine

```
CREATED
  │
  ▼
CLONING ──(fail)──▶ FAILED
  │
  ▼
BRANCH_SETUP ──(fail)──▶ FAILED
  │
  ▼
REPO_ANALYSIS ──(fail)──▶ FAILED
  │
  ▼
PLAN_GENERATED
  │
  ▼
WAITING_APPROVAL ──(reject)──▶ REJECTED
  │
  ▼
APPROVED
  │
  ▼
CODE_MODIFICATION ──(fail)──▶ FAILED
  │
  ▼
TEST_EXECUTION ──(fail)──▶ TEST_FAILED
  │
  ▼
COMMIT_PUSH ──(fail)──▶ FAILED
  │
  ▼
PR_CREATED
  │
  ▼
COMPLETED
```

**Additional States:** `CANCELLED` (user stopped), `TIMED_OUT` (exceeded max duration)

---

## 🧠 Worker Execution Flow (Detailed)

### Step 1: Clone Repository
- `git clone --depth 1 --single-branch -b <branch> <repo_url> <workspace_dir>`
- Validate clone success
- Log: file count, total size

### Step 2: Branch Setup
- `git checkout <branch>`
- `git checkout -b feature/arap-<job_id>`
- Configure git user from input

### Step 3: Analyze Repository
- Walk directory tree
- Detect language via marker files
- Detect build tool, test framework
- Extract key files for AI context

### Step 4: Generate Plan (AI)
- Send repo structure + task description to AI
- Receive structured JSON plan
- Display plan to user

### Step 5: Wait for Approval
- Blocks until user approves or rejects
- Timeout: 30 minutes (configurable)

### Step 6: Apply Changes
- Execute plan steps deterministically
- Create / modify / delete files as specified

### Step 7: Run Tests
| Test Mode  | Action                                      |
|------------|---------------------------------------------|
| `NEW`      | AI generates tests → run them               |
| `EXISTING` | Auto-detect runner → execute existing tests  |
| `SKIP`     | Skip testing entirely                        |

### Step 8: Commit & Push
- `git add . && git commit -m "<msg>" && git push`

### Step 9: Create PR
- Azure DevOps REST API
- Source: `feature/arap-<job_id>` → Target: `<user_branch>`

---

## 🔌 Backend API Specification

| Method | Endpoint                  | Description         |
|--------|---------------------------|---------------------|
| POST   | `/api/jobs`               | Create a new job    |
| GET    | `/api/jobs/{id}`          | Get job status      |
| GET    | `/api/jobs/{id}/logs`     | Stream logs (SSE)   |
| GET    | `/api/jobs/{id}/plan`     | Get generated plan  |
| POST   | `/api/jobs/{id}/approve`  | Approve/reject plan |
| POST   | `/api/jobs/{id}/stop`     | Stop execution      |
| GET    | `/api/health`             | Health check        |

---

## 🖥️ Terminal Streaming

```
Worker → IBM MQ Topic → FastAPI SSE → Frontend (xterm.js)
```

---

## 🧪 Repository Detection

| Marker File          | Language | Test Command       |
|----------------------|----------|--------------------|
| `pom.xml`            | Java     | `mvn test`         |
| `build.gradle`       | Java     | `gradle test`      |
| `package.json`       | Node.js  | `npm test`         |
| `requirements.txt`   | Python   | `pytest`           |
| `pyproject.toml`     | Python   | `pytest`           |
| `go.mod`             | Go       | `go test ./...`    |

---

## 📂 Folder Structure

### Backend
```
backend/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── api/
│   ├── models/
│   ├── services/
│   ├── workers/
│   ├── ai/
│   └── utils/
├── worker.py
├── Dockerfile
└── requirements.txt
```

### Frontend
```
frontend/
├── app/
│   ├── page.tsx
│   └── dashboard/[jobId]/page.tsx
├── components/
├── lib/
├── hooks/
├── Dockerfile
└── package.json
```

---

## ⏱️ Development Effort Estimate

| Week | Focus                      | Hours | Confidence |
|------|----------------------------|-------|------------|
| 1    | Foundation & scaffolding   | 40    | 90%        |
| 2    | Core pipeline & streaming  | 40    | 80%        |
| 3    | AI integration & approval  | 40    | 70%        |
| 4    | Testing, PR & polish       | 40    | 75%        |

**Total: ~160 hours (4 weeks, 1 developer)**

---

## 📊 Completion Probability

| Timeframe | MVP    | Full Feature |
|-----------|--------|--------------|
| 2 weeks   | 60%    | 15%          |
| 4 weeks   | 85%    | 55%          |
| 6 weeks   | 95%    | 80%          |
| 8 weeks   | 99%    | 95%          |

---

## ⚠️ Risks & Limitations

| Risk                          | Impact | Mitigation                                |
|-------------------------------|--------|-------------------------------------------|
| Repo structure variability    | High   | Support top 3 languages first             |
| AI-generated code quality     | High   | Human approval gate, test validation       |
| Test flakiness                | Medium | Retry logic, clear failure reporting       |
| Azure DevOps API rate limits  | Medium | Exponential backoff                       |
| Docker resource consumption   | Medium | Container limits, auto-cleanup            |
| PAT token security            | High   | Encrypt at rest, never log                |
| Large repositories            | Medium | Shallow clone, selective reading          |

---

## 🚧 MVP Scope

### ✅ Included
- Landing page with input form
- Azure DevOps repo integration
- Java, Node.js, Python support
- AI plan generation + approval gate
- Code modification + test execution
- Git commit & push + PR creation
- Live terminal streaming
- Stop/cancel execution

### ❌ Excluded
- Multi-repo orchestration
- Full autonomy (no-approval mode)
- GitHub / GitLab / Bitbucket support
- Team/org multi-user support
- Job history & analytics
- Webhook-triggered jobs

---

## 📈 Success Criteria

1. User submits repo + task via landing page
2. System clones and analyzes repo correctly
3. AI generates a reviewable plan
4. User can approve/reject the plan
5. Code changes are applied correctly
6. Tests pass (when applicable)
7. Changes committed and pushed
8. PR created in Azure DevOps
9. Live logs stream in real-time
10. User can stop execution at any point

---

## 🧠 Key Design Principle

> **AI generates the plan. System executes deterministically. User controls approval.**

---

## 🔥 Goal

Build a **fast, reliable, human-controlled AI development pipeline** capable of automating real repository changes safely — from task description to Pull Request.

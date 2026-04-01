# ARAP — AI Repo Automation Platform

> A **spec-driven**, **agentic AI** platform that autonomously automates repository code changes end-to-end — from natural-language task description to a reviewed, tested, and merged Pull Request — with live terminal visibility and human-in-the-loop approval gates.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![Next.js 14](https://img.shields.io/badge/Next.js-14-black.svg)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111+-green.svg)](https://fastapi.tiangolo.com/)
[![IBM MQ](https://img.shields.io/badge/IBM%20MQ-9.x-blue.svg)](https://www.ibm.com/products/mq)
[![Docker](https://img.shields.io/badge/Docker-sandbox-2496ED.svg)](https://www.docker.com/)
[![Spec-Driven](https://img.shields.io/badge/built%20with-Spec--Kit-orange.svg)](specs/README.md)

---

## ✨ What Makes This Different

ARAP is not a simple code-gen tool. It combines three advanced techniques:

| Technique | What it means here |
|---|---|
| 🧠 **Agentic AI Loop** | The AI iterates with tool calls (read file, search, patch, run tests) up to 200 times per job — not just a single prompt |
| 📐 **Spec-Kit Methodology** | Every feature was defined as a machine-readable spec *before* any code was written — 20 complete specs drive the entire codebase |
| 🔒 **Human-in-the-Loop** | A mandatory approval gate blocks execution until you review and sign off the AI's plan |

---

## 🔄 How It Works

```
┌─────────────────────────────────────────────────────────────────────┐
│  1. You submit:  repo URL  +  task description  +  test mode        │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│  2. AI analyses the codebase                                        │
│     • Auto-detects language / build tool / test framework           │
│     • Reads key files (README, entrypoints, config)                 │
│     • Builds a directory tree for the LLM context window            │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│  3. AI Planner generates a structured JSON execution plan           │
│     • File-level operations: CREATE / MODIFY / DELETE               │
│     • Unified diffs for modifications                               │
│     • Risk assessment: low / medium / high                          │
│     • Reasoning per step — fully reviewable by you                  │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│  4. ⛔ APPROVAL GATE — you review the plan in the UI               │
│     Approve → execution continues   Reject → job cancelled          │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│  5. Agentic execution loop (up to 200 tool-call iterations)         │
│     • Apply code changes in isolated Docker sandbox                 │
│     • Run tests, capture output                                     │
│     • Git commit + push to feature branch                           │
│     • Create Pull Request automatically                             │
└─────────────────────────────────────────────────────────────────────┘
```

Every step streams live logs to your browser terminal via SSE.

---

## 🏗️ Architecture

```
Browser (Next.js 14 + xterm.js)
         │  REST + SSE
         ▼
Backend API (FastAPI)  ──── IBM MQ ────  Worker (Python)
         │                                      │
         │◄──────── Job state / logs ───────────┤
         │                                      │
         │                            ┌─────────┴──────────┐
         │                            │  Docker Sandbox     │
         │                            │  (per-job isolated) │
         │                            └─────────┬──────────┘
         │                                      │
         │                            ┌─────────┴──────────┐
         │                            │  Git Remote         │
         │                            │  (any provider)     │
         └────────────────────────────┴────────────────────┘
```

---

## 🧠 AI & Agentic Capabilities

### Agentic Tool-Calling Loop

The worker runs a **ReAct-style agentic loop** — the LLM doesn't just generate code once; it reasons, calls tools, observes results, and iterates:

```
┌──────────────────────────────────────────────────┐
│  LLM Reasoning Step                              │
│  "I need to read the current file first..."      │
└───────────────┬──────────────────────────────────┘
                │  tool_call: read_file("src/api.py")
                ▼
┌──────────────────────────────────────────────────┐
│  Tool Execution                                  │
│  Returns file contents to the LLM               │
└───────────────┬──────────────────────────────────┘
                │  observation: <file content>
                ▼
┌──────────────────────────────────────────────────┐
│  LLM Reasoning Step                              │
│  "Now I can see the structure, I'll patch        │
│   line 42 and add the new endpoint..."           │
└───────────────┬──────────────────────────────────┘
                │  tool_call: apply_patch(...)
                ▼
         (loop up to 200 iterations)
```

**Available AI tools:**
- `read_file` — inspect any file in the repo
- `list_directory` — explore repo structure
- `apply_patch` — apply a unified diff
- `create_file` — write a new file
- `delete_file` — remove a file
- `run_command` — execute shell commands in the sandbox
- `run_tests` — trigger test suite and capture results
- `search_code` — grep/search across the codebase

### Structured JSON Plan Output

The AI Planner uses **structured outputs / JSON mode** — not free-form text — guaranteeing a machine-parseable plan every time:

```json
{
  "summary": "Add /health endpoint to FastAPI app and corresponding test",
  "risk_level": "low",
  "estimated_files_changed": 2,
  "steps": [
    {
      "step_id": 1,
      "action": "MODIFY",
      "file_path": "backend/main.py",
      "description": "Add GET /health endpoint",
      "diff": "@@ -10,0 +11,5 @@\n+@app.get('/health')\n+def health():\n+    return {'status': 'ok'}",
      "reasoning": "The task requires a health check endpoint"
    },
    {
      "step_id": 2,
      "action": "CREATE",
      "file_path": "backend/tests/test_health.py",
      "description": "Add pytest test for /health",
      "content": "...",
      "reasoning": "Test mode is NEW — generate coverage for the new endpoint"
    }
  ]
}
```

### Multi-Provider LLM Support

Plug in **any OpenAI-compatible API** — switch providers in `.env` without code changes:

| Provider | Best For |
|---|---|
| [OpenRouter](https://openrouter.ai) | Access to 100+ models, including free tiers |
| [NVIDIA NIM](https://nim.api.nvidia.com) | High-quality open-weight models (DeepSeek, Llama, Qwen) |
| [Groq](https://console.groq.com) | Ultra-low latency — fastest inference available |
| [Google Gemini](https://aistudio.google.com) | Long context window, Gemma/Gemini family |
| [OpenAI](https://platform.openai.com) | GPT-4o, o3, o4-mini — highest capability ceiling |

Extended thinking / reasoning mode (`OPENAI_REASONING_ENABLED=true`) supported for providers like OpenRouter that expose it.

---

## 📐 Built with Spec-Kit — Spec-Driven Development

This project was built using a **spec-first methodology** powered by [Kiro](https://kiro.dev) — an AI IDE that enforces writing complete machine-readable specs before a single line of code.

### What is Spec-Driven Development?

```
Traditional:  Idea → Code → (maybe) Docs → (maybe) Tests
Spec-Driven:  Idea → Spec → Code ← Tests ← Docs
                      ↑
              AI reads & implements from the spec
```

Every component in ARAP has a corresponding spec file in [`specs/`](specs/). The specs are **not documentation written after the fact** — they are the **source of truth** that drove implementation.

### The 20-Spec Library

| # | Spec | Covers |
|---|---|---|
| [00](specs/00-overview.md) | Overview | Project goals, glossary, user stories |
| [01](specs/01-architecture.md) | Architecture | System design, component diagram, data flow |
| [02](specs/02-data-models.md) | Data Models | All Pydantic + TypeScript models |
| [03](specs/03-api-contracts.md) | API Contracts | OpenAPI-style endpoint specifications |
| [04](specs/04-job-state-machine.md) | State Machine | Job lifecycle, all state transitions |
| [05](specs/05-landing-page.md) | Landing Page | UI layout, form validation, UX flow |
| [06](specs/06-dashboard.md) | Dashboard | Split-screen monitoring UI spec |
| [07](specs/07-terminal-streaming.md) | Terminal Streaming | SSE protocol + xterm.js integration |
| [08](specs/08-git-operations.md) | Git Operations | Clone, branch, commit, push logic |
| [09](specs/09-repo-analysis.md) | Repo Analysis | Language/framework auto-detection |
| [10](specs/10-ai-planner.md) | AI Planner | LLM prompts, JSON schema, plan format |
| [11](specs/11-code-modification.md) | Code Modification | Deterministic file CRUD execution |
| [12](specs/12-test-execution.md) | Test Execution | Multi-language test runner detection |
| [13](specs/13-pr-creation.md) | PR Creation | Pull Request automation |
| [14](specs/14-docker-sandbox.md) | Docker Sandbox | Container isolation, limits, lifecycle |
| [15](specs/15-security.md) | Security | PAT handling, secrets, input validation |
| [16](specs/16-error-handling.md) | Error Handling | Error taxonomy, recovery strategies |
| [17](specs/17-config-env.md) | Config & Env | All environment variables |
| [18](specs/18-devops-deployment.md) | DevOps | Docker Compose, CI/CD pipeline |
| [19](specs/19-testing-strategy.md) | Testing Strategy | Unit, integration, E2E test plan |

> **All 20 specs are ✅ Complete** — see [`specs/README.md`](specs/README.md) for the full status table.

---

## 🛠️ Tech Stack (Deep Dive)

### Frontend

| Technology | Version | Purpose |
|---|---|---|
| **Next.js** | 14 (App Router) | React framework, SSR, routing |
| **TypeScript** | 5.x | Type safety across all components |
| **Tailwind CSS** | 3.x | Utility-first styling |
| **xterm.js** | 5.x | Full terminal emulator in the browser |
| **Server-Sent Events** | Native | Real-time log streaming from backend |

### Backend

| Technology | Version | Purpose |
|---|---|---|
| **FastAPI** | 0.111+ | Async REST API, OpenAPI docs auto-generated |
| **Python** | 3.11+ | Async/await, type hints throughout |
| **Pydantic v2** | 2.x | Data validation, settings management |
| **pydantic-settings** | 2.x | `.env` → typed `Settings` object |
| **pymqi** | latest | IBM MQ client (Python bindings) |
| **docker SDK** | 7.x | Programmatic container management |
| **SSE-Starlette** | latest | Server-Sent Events endpoint support |

### Infrastructure

| Technology | Purpose |
|---|---|
| **IBM MQ** | Durable job queue + pub/sub log topic streaming |
| **Docker** | Per-job isolated execution sandbox |
| **Docker Compose** | Local full-stack orchestration (4 services) |

### AI / LLM Layer

| Technology | Purpose |
|---|---|
| **OpenAI Python SDK** | Universal client — works with any compatible endpoint |
| **Structured Outputs / JSON mode** | Guaranteed parseable plan from the LLM |
| **Tool-calling (function calling)** | Agentic loop — LLM invokes file/shell/test tools |
| **Configurable provider** | Swap model/endpoint via env vars, zero code changes |

---

## 🚀 Quick Start

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and Docker Compose v2
- An OpenAI-compatible API key (see [AI Provider](#-ai--agentic-capabilities) section above)
- (Optional) Node.js 20+ and Python 3.11+ for local development without Docker

### 1. Clone

```bash
git clone https://github.com/rakeshkumargupt/AutoSpecAIDeveloper.git
cd AutoSpecAIDeveloper
```

### 2. Configure

```bash
cp .env.example .env
```

Open `.env` and set at minimum:

```dotenv
OPENAI_API_KEY=your-key-here
OPENAI_MODEL=minimax/minimax-m2.5:free     # free model on OpenRouter to get started
OPENAI_API_BASE=https://openrouter.ai/api/v1
```

### 3. Start

```bash
docker compose up --build
```

| Service | URL |
|---|---|
| **Frontend** | http://localhost:3000 |
| **Backend API** | http://localhost:8000 |
| **API Docs (Swagger)** | http://localhost:8000/docs |
| **IBM MQ Console** | https://localhost:9443/ibmmq/console |

### 4. Submit a Job

Open http://localhost:3000 → enter a public Git repo URL + describe the task → watch the AI work.

---

## 📁 Project Structure

```
.
├── backend/
│   ├── api/                 # FastAPI route handlers
│   ├── models/              # Pydantic data models & schemas
│   ├── services/            # Job store, MQ connection, MQ manager
│   ├── workers/
│   │   ├── worker.py        # Job orchestrator (pipeline runner)
│   │   ├── ai_agent.py      # ★ Agentic tool-calling loop
│   │   ├── ai_planner.py    # ★ LLM plan generation (structured JSON)
│   │   ├── repo_analyzer.py # Language/framework auto-detection
│   │   ├── code_modifier.py # Deterministic file CREATE/MODIFY/DELETE
│   │   ├── test_runner.py   # Multi-language test execution
│   │   ├── git_ops.py       # Clone, branch, commit, push
│   │   ├── pr_creator.py    # Pull Request creation
│   │   └── sandbox.py       # Docker container lifecycle
│   ├── config.py            # Pydantic v2 Settings (all env vars typed)
│   ├── main.py              # FastAPI app entry point
│   ├── pyproject.toml       # Python dependencies
│   └── Dockerfile
│
├── frontend/
│   ├── app/
│   │   ├── page.tsx         # Landing page + job submission form
│   │   └── dashboard/       # Live monitoring dashboard
│   ├── components/
│   │   ├── terminal-panel.tsx    # xterm.js terminal integration
│   │   ├── plan-viewer.tsx       # AI plan review UI
│   │   ├── execution-timeline.tsx
│   │   └── status-badge.tsx
│   ├── hooks/
│   │   ├── use-sse.ts            # SSE hook for live log streaming
│   │   └── use-job-status.ts
│   ├── lib/
│   │   ├── api-client.ts         # Typed REST API client
│   │   └── types.ts              # Shared TypeScript types
│   └── Dockerfile
│
├── ibmmq/config/            # IBM MQ queue/topic definitions (MQSC)
├── specs/                   # ★ 20 complete spec documents
├── docker-compose.yml
├── .env.example             # ← start here
└── LICENSE
```

---

## 🔧 Configuration Reference

| Variable | Default | Description |
|---|---|---|
| `OPENAI_API_KEY` | *(required)* | API key for your LLM provider |
| `OPENAI_MODEL` | `minimax/minimax-m2.5:free` | Model identifier |
| `OPENAI_API_BASE` | `https://openrouter.ai/api/v1` | Provider base URL |
| `OPENAI_REASONING_ENABLED` | `false` | Enable extended thinking mode |
| `AGENT_MAX_ITERATIONS` | `200` | Max agentic loop iterations per job |
| `IBM_MQ_HOST` | `ibmmq` | IBM MQ hostname |
| `IBM_MQ_PORT` | `1414` | IBM MQ port |
| `IBM_MQ_QUEUE_MANAGER` | `QM1` | Queue manager name |
| `IBM_MQ_CHANNEL` | `DEV.APP.SVRCONN` | MQ channel |
| `IBM_MQ_JOB_QUEUE` | `DEV.QUEUE.1` | Job queue name |
| `JOB_TIMEOUT_MINUTES` | `300` | Max job duration |
| `MAX_CONCURRENT_JOBS` | `100` | Worker concurrency limit |
| `CORS_ORIGINS` | `http://localhost:3000` | Allowed frontend origins |
| `LOG_LEVEL` | `INFO` | Logging verbosity |

---

## 🔐 Security

- PAT / API tokens redacted from all logs via regex scrubbing
- Each job isolated in its own Docker container (no cross-job access)
- Container resource limits: 512 MB RAM, 50% CPU per job
- Input validation on all API endpoints (Pydantic v2)
- File-path sanitisation — directory traversal prevention
- Full security model: [`specs/15-security.md`](specs/15-security.md)

---

## 🧪 Development

### Backend only

```bash
cd backend
pip install -e ".[dev]"
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend only

```bash
cd frontend
npm install
npm run dev
```

### Logs

```bash
docker compose logs -f           # all services
docker compose logs -f worker    # AI agent logs
docker compose logs -f backend   # API logs
```

---

## 🗺️ Roadmap

- [ ] GitHub / GitLab native OAuth (no PAT required)
- [ ] Multi-repository / monorepo job support
- [ ] Webhook-triggered jobs (CI/CD integration)
- [ ] Team collaboration — shared job history, audit logs
- [ ] Model benchmarking — compare plan quality across providers
- [ ] MCP (Model Context Protocol) tool server integration

---

## Contributing

Contributions welcome — open an issue or PR. The spec files in [`specs/`](specs/) are the best place to understand intent before touching code.

---

## License

[MIT](LICENSE) © 2026 Rakesh Gupta

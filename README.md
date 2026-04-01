# ARAP — AI Repo Automation Platform

> A spec-driven, AI-powered platform that automates repository code changes end-to-end: from task description to merged Pull Request — with live terminal visibility and human-in-the-loop approval.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![Next.js 14](https://img.shields.io/badge/Next.js-14-black.svg)](https://nextjs.org/)

---

## What It Does

1. **Submit** a task (repository URL + description)
2. **AI plans** the changes — file-by-file operations with reasoning
3. **You approve** the plan before any code is touched
4. **Automated execution** clones the repo, applies changes, runs tests
5. **PR created** automatically on your Git provider
6. **Monitor everything** via a live streaming terminal in your browser

---

## Architecture

```
Browser (Next.js)
      │
      ▼
Backend API (FastAPI)  ─────→  IBM MQ  ─────→  Worker (Python)
      │                                               │
      ◄──────── SSE / REST ─────────────────────────-┘
                                                      │
                                            Docker Sandbox (tests)
                                                      │
                                               Git Remote (PR)
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | Next.js 14, TypeScript, Tailwind CSS, xterm.js |
| **Backend** | FastAPI, Python 3.11+, Pydantic v2 |
| **Message Queue** | IBM MQ (Docker or external) |
| **AI / LLM** | Any OpenAI-compatible API (OpenRouter, NVIDIA NIM, Groq, Gemini, etc.) |
| **Execution** | Docker containers (isolated sandboxes per job) |
| **VCS** | Any Git remote — GitHub, GitLab, Azure DevOps, Bitbucket |

---

## Quick Start

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and Docker Compose v2
- An OpenAI-compatible API key (see [AI provider options](#ai-provider))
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
# Pick any OpenAI-compatible provider
OPENAI_API_KEY=your-key-here
OPENAI_MODEL=minimax/minimax-m2.5:free          # example: free model on OpenRouter
OPENAI_API_BASE=https://openrouter.ai/api/v1
```

### 3. Start

```bash
docker compose up --build
```

Services started:

| Service | URL |
|---|---|
| **Frontend** | http://localhost:3000 |
| **Backend API** | http://localhost:8000 |
| **API Docs** | http://localhost:8000/docs |
| **IBM MQ Console** | https://localhost:9443/ibmmq/console |
| **Worker** | *(background — no HTTP port)* |

### 4. Use It

Open http://localhost:3000, enter a Git repository URL and task description, then follow the live execution.

---

## AI Provider

ARAP works with **any OpenAI-compatible API**. Configure via `.env`:

| Provider | `OPENAI_API_BASE` | Notes |
|---|---|---|
| [OpenRouter](https://openrouter.ai) | `https://openrouter.ai/api/v1` | Many free models available |
| [NVIDIA NIM](https://nim.api.nvidia.com) | `https://nim.api.nvidia.com/v1` | High-quality open models |
| [Groq](https://console.groq.com) | `https://api.groq.com/openai/v1` | Very fast inference |
| [Google Gemini](https://aistudio.google.com) | `https://generativelanguage.googleapis.com/v1beta/openai/` | Gemma/Gemini models |
| [OpenAI](https://platform.openai.com) | `https://api.openai.com/v1` | GPT-4o, o3, etc. |

See `.env.example` for ready-to-use provider configuration blocks.

---

## Project Structure

```
.
├── backend/                 # FastAPI backend + async worker
│   ├── api/                 #   REST route handlers
│   ├── models/              #   Pydantic data models
│   ├── services/            #   Business logic (job store, MQ client)
│   ├── workers/             #   Background job pipeline
│   │   ├── worker.py        #     Job orchestrator
│   │   ├── ai_planner.py    #     LLM plan generation
│   │   ├── ai_agent.py      #     Agentic tool-calling loop
│   │   ├── code_modifier.py #     File CREATE/MODIFY/DELETE
│   │   ├── git_ops.py       #     Clone, branch, commit, push
│   │   ├── pr_creator.py    #     Pull Request creation
│   │   ├── repo_analyzer.py #     Repository structure analysis
│   │   ├── sandbox.py       #     Docker sandbox execution
│   │   └── test_runner.py   #     Test execution
│   ├── config.py            #   Settings (Pydantic v2 BaseSettings)
│   ├── main.py              #   FastAPI app entry point
│   ├── pyproject.toml       #   Python dependencies
│   └── Dockerfile
│
├── frontend/                # Next.js 14 frontend
│   ├── app/
│   │   ├── page.tsx         #   Landing / job submission page
│   │   └── dashboard/       #   Live job monitoring dashboard
│   ├── components/          #   Reusable React components
│   ├── hooks/               #   Custom hooks (SSE, job status)
│   ├── lib/                 #   API client, type definitions
│   └── Dockerfile
│
├── ibmmq/config/            # IBM MQ queue definitions (MQSC)
├── specs/                   # Detailed spec documents (00–19)
├── docker-compose.yml       # Full stack orchestration
├── .env.example             # Environment variable template ← start here
└── README.md
```

---

## Job Pipeline

The worker executes a 10-step pipeline per job:

```
1.  Clone repository
2.  Create feature branch
3.  Analyse repository structure
4.  Generate AI execution plan  ◄── LLM
5.  Wait for human approval     ◄── YOU
6.  Apply code changes
7.  Run tests (Docker sandbox)
8.  Commit & push
9.  Create Pull Request
10. Cleanup
```

Every step streams logs to the frontend terminal in real time via SSE.

---

## Development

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

### View logs

```bash
docker compose logs -f          # all services
docker compose logs -f worker   # worker only
docker compose logs -f backend  # backend only
```

### Stop

```bash
docker compose down
```

---

## Configuration Reference

All settings are controlled via environment variables (see `.env.example`).

| Variable | Default | Description |
|---|---|---|
| `OPENAI_API_KEY` | *(required)* | API key for your LLM provider |
| `OPENAI_MODEL` | `minimax/minimax-m2.5:free` | Model name |
| `OPENAI_API_BASE` | `https://openrouter.ai/api/v1` | Provider base URL |
| `OPENAI_REASONING_ENABLED` | `false` | Enable extended thinking (OpenRouter) |
| `IBM_MQ_HOST` | `ibmmq` | IBM MQ hostname |
| `IBM_MQ_PORT` | `1414` | IBM MQ port |
| `IBM_MQ_QUEUE_MANAGER` | `QM1` | Queue manager name |
| `IBM_MQ_CHANNEL` | `DEV.APP.SVRCONN` | MQ channel |
| `IBM_MQ_JOB_QUEUE` | `DEV.QUEUE.1` | Job queue name |
| `AGENT_MAX_ITERATIONS` | `200` | Max LLM tool-calling iterations |
| `JOB_TIMEOUT_MINUTES` | `300` | Max job duration |
| `MAX_CONCURRENT_JOBS` | `100` | Concurrency limit |
| `CORS_ORIGINS` | `http://localhost:3000` | Allowed frontend origins |
| `LOG_LEVEL` | `INFO` | Logging level |

---

## Troubleshooting

**Backend won't start**
- Ensure IBM MQ container is healthy: `docker compose ps`
- Check logs: `docker compose logs backend`

**Worker not processing jobs**
- Verify Docker socket is mounted: `docker inspect arap-worker`
- Check worker logs: `docker compose logs worker`

**Frontend can't connect to backend**
- Confirm backend is on port 8000: `docker compose ps`
- Check `NEXT_PUBLIC_API_URL` in `frontend/.env.example`

**Container cleanup**
```bash
docker ps -a | grep arap-job   # list leftover job containers
docker compose down -v         # full teardown including volumes
```

---

## Security

- PAT tokens are redacted from all logs
- Each job runs in an isolated Docker container
- Input validation on all API endpoints
- File-path sanitisation to prevent directory traversal
- See [`specs/15-security.md`](specs/15-security.md) for the full security model

---

## Contributing

Contributions are welcome! Please open an issue or pull request.

Potential enhancements:
- GitHub / GitLab / Bitbucket native OAuth
- Multi-repository / monorepo support
- Team collaboration and audit logs
- Webhook-triggered jobs
- Advanced analytics dashboard

---

## License

[MIT](LICENSE) © 2026 Rakesh Gupta

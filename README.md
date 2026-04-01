# ARAP - AI Repo Automation Platform

A web-based system that automates repository code changes through AI-powered planning and deterministic execution. Users submit a task description and repository URL, the system generates an execution plan, gets approval, applies changes, runs tests, and creates a Pull Request—all with live terminal visibility.

## Architecture

```
Frontend (Next.js) ←→ Backend API (FastAPI) ←→ IBM MQ ←→ Worker (Python) ←→ Docker Sandbox
                                                                    ↓
                                                            Azure DevOps (Git + API)
```

## Tech Stack

- **Frontend**: Next.js 14+, TypeScript, Tailwind CSS, xterm.js
- **Backend**: FastAPI, Python 3.11+, Pydantic v2
- **Message Queue**: IBM MQ (external at 10.121.3.78:62005)
- **Execution**: Docker containers for isolated job execution
- **AI**: Azure OpenAI (GPT-4o/4.1)
- **VCS**: Azure DevOps Git repositories

## Prerequisites

- Docker and Docker Compose
- Node.js 20+ (for local frontend development)
- Python 3.11+ (for local backend development)
- Access to IBM MQ at 10.121.3.78:62005
- Azure OpenAI API credentials
- Azure DevOps account with PAT token

## Quick Start

### 1. Clone the Repository

```bash
git clone <repository-url>
cd ai-repo-automation-platform
```

### 2. Configure Environment Variables

Create a `.env` file in the root directory:

```bash
# Azure OpenAI Configuration
AZURE_OPENAI_ENDPOINT=https://your-endpoint.openai.azure.com/
AZURE_OPENAI_API_KEY=your-api-key-here
AZURE_OPENAI_DEPLOYMENT=gpt-4o
```

### 3. Start All Services

```bash
docker compose up --build
```

This will start:
- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **Worker**: Background job processor

### 4. Verify Services

Check the backend health:
```bash
curl http://localhost:8000/api/health
```

Open the frontend:
```bash
open http://localhost:3000
```

## Project Structure

```
.
├── backend/                 # FastAPI backend
│   ├── api/                # API route handlers
│   ├── models/             # Pydantic data models
│   ├── services/           # Business logic services
│   ├── workers/            # Background job workers
│   ├── utils/              # Utility functions
│   ├── main.py             # FastAPI application entry
│   ├── config.py           # Configuration management
│   ├── pyproject.toml      # Python dependencies
│   └── Dockerfile          # Backend container image
│
├── frontend/               # Next.js frontend
│   ├── app/                # Next.js App Router
│   │   ├── page.tsx        # Landing page
│   │   ├── layout.tsx      # Root layout
│   │   └── globals.css     # Global styles
│   ├── components/         # React components (to be added)
│   ├── lib/                # Utilities (to be added)
│   ├── package.json        # Node dependencies
│   ├── tsconfig.json       # TypeScript config
│   ├── tailwind.config.ts  # Tailwind CSS config
│   └── Dockerfile          # Frontend container image
│
├── docker-compose.yml      # Multi-service orchestration
└── README.md               # This file
```

## Development

### Backend Development

Run the backend locally without Docker:

```bash
cd backend
pip install -e .
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend Development

Run the frontend locally without Docker:

```bash
cd frontend
npm install
npm run dev
```

### View Logs

```bash
# All services
docker compose logs -f

# Specific service
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f worker
```

### Stop Services

```bash
docker compose down
```

### Rebuild After Changes

```bash
docker compose up --build
```

## IBM MQ Configuration

The system connects to an external IBM MQ instance:

- **Host**: 10.121.3.78
- **Port**: 62005
- **Queue Manager**: EKYCINDSIT.QM
- **Channel**: EKYCINDSIT.SVRCONN
- **Job Queue**: EKYCINDSIT.IN
- **Log Topic Pattern**: ARAP/LOGS/<job_id>
- **State Topic Pattern**: ARAP/STATE/<job_id>

Ensure network connectivity to the IBM MQ server before starting services.

## API Documentation

Once the backend is running, access the interactive API documentation:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Key Features

1. **Job Submission**: Web form for repository URL, task description, and configuration
2. **AI Planning**: Automated execution plan generation with file-level operations
3. **Approval Gate**: Human-in-the-loop approval before code changes
4. **Live Monitoring**: Real-time terminal streaming with xterm.js
5. **Code Modification**: Deterministic file operations (CREATE/MODIFY/DELETE)
6. **Test Execution**: Support for NEW/EXISTING/SKIP test modes
7. **Git Operations**: Automated branching, committing, and pushing
8. **PR Creation**: Automatic Azure DevOps Pull Request creation
9. **Job Control**: Stop running jobs at any time

## Workflow

1. User submits job via landing page
2. Backend validates and enqueues job to IBM MQ
3. Worker picks up job and starts 10-step pipeline:
   - Clone repository
   - Setup feature branch
   - Analyze repository structure
   - Generate AI execution plan
   - Wait for user approval
   - Apply code changes
   - Run tests
   - Commit and push
   - Create Pull Request
   - Complete and cleanup
4. User monitors progress via live terminal
5. User accesses PR link on completion

## Troubleshooting

### Backend won't start
- Check IBM MQ connectivity: `telnet 10.121.3.78 62005`
- Verify Azure OpenAI credentials in `.env`
- Check Docker daemon is running

### Frontend can't connect to backend
- Ensure backend is running on port 8000
- Check CORS configuration in `backend/main.py`
- Verify `NEXT_PUBLIC_API_URL` in frontend environment

### Worker not processing jobs
- Check IBM MQ queue depth
- Verify Docker socket is mounted: `/var/run/docker.sock`
- Check worker logs: `docker compose logs worker`

### Container cleanup issues
- Manually remove containers: `docker ps -a | grep arap-job`
- Clean up workspaces: `rm -rf workspaces/*`

## Security Notes

- PAT tokens are encrypted at rest
- Credentials are never logged
- Job execution is isolated in Docker containers
- Input validation on all API endpoints
- File path sanitization to prevent directory traversal

## Contributing

This is an MVP implementation. Future enhancements:
- Multi-repository support
- GitHub/GitLab integration
- Team collaboration features
- Advanced analytics and reporting
- Webhook-triggered jobs

## License

[Add license information]

## Support

For issues and questions, please contact the development team.

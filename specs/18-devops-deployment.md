# 18 — DevOps & Deployment Spec

> Docker Compose for local dev. Production deployment guidance.
> IBM MQ is an **external** service at `<your-mq-host>:<your-mq-port>` — not managed by Docker Compose.

---

## Docker Compose (Local Development)

```yaml
# docker-compose.yml
version: "3.9"

services:
  # --- Frontend ---
  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    ports:
      - "3000:3000"
    environment:
      - NEXT_PUBLIC_API_URL=http://localhost:8000
    depends_on:
      - backend
    networks:
      - arap-network

  # --- Backend API ---
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    ports:
      - "8000:8000"
    env_file:
      - .env
    environment:
      - IBM_MQ_QUEUE_MANAGER=EKYCINDSIT.QM
      - IBM_MQ_CHANNEL=EKYCINDSIT.SVRCONN
      - IBM_MQ_CONN_NAME=<your-mq-host>(<your-mq-port>)
      - IBM_MQ_HOST=<your-mq-host>
      - IBM_MQ_PORT=<your-mq-port>
      - IBM_MQ_QUEUE_NAME=EKYCINDSIT.IN
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock  # Docker-in-Docker
      - arap-workspaces:/tmp/arap
    networks:
      - arap-network

  # --- Worker ---
  worker:
    build:
      context: ./backend
      dockerfile: Dockerfile
    command: python worker.py
    env_file:
      - .env
    environment:
      - IBM_MQ_QUEUE_MANAGER=EKYCINDSIT.QM
      - IBM_MQ_CHANNEL=EKYCINDSIT.SVRCONN
      - IBM_MQ_CONN_NAME=<your-mq-host>(<your-mq-port>)
      - IBM_MQ_HOST=<your-mq-host>
      - IBM_MQ_PORT=<your-mq-port>
      - IBM_MQ_QUEUE_NAME=EKYCINDSIT.IN
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - arap-workspaces:/tmp/arap
    networks:
      - arap-network

volumes:
  arap-workspaces:

networks:
  arap-network:
    driver: bridge
```

> **Note:** IBM MQ (`EKYCINDSIT.QM` at `<your-mq-host>:<your-mq-port>`) is an external service.
> Backend and Worker connect to it over the network — no MQ container is managed here.

---

## Dockerfiles

### Backend Dockerfile

```dockerfile
# backend/Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies (git + IBM MQ client libraries)
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install IBM MQ redistributable client
RUN mkdir -p /opt/mqm && \
    curl -LO https://public.dhe.ibm.com/ibmdl/export/pub/software/websphere/messaging/mqdev/redist/9.3.5.1-IBM-MQC-Redist-LinuxX64.tar.gz && \
    tar -xzf 9.3.5.1-IBM-MQC-Redist-LinuxX64.tar.gz -C /opt/mqm && \
    rm 9.3.5.1-IBM-MQC-Redist-LinuxX64.tar.gz

ENV LD_LIBRARY_PATH=/opt/mqm/lib64
ENV MQ_HOME=/opt/mqm

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Run
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Frontend Dockerfile

```dockerfile
# frontend/Dockerfile
FROM node:20-alpine AS builder

WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:20-alpine AS runner
WORKDIR /app
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/public ./public

EXPOSE 3000
CMD ["node", "server.js"]
```

### Sandbox Dockerfile

```dockerfile
# Dockerfile.sandbox
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    patch \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir pytest

WORKDIR /workspace
```

---

## Development Commands

```bash
# Start all services
docker compose up --build

# Start in background
docker compose up -d

# View logs
docker compose logs -f backend worker

# Restart worker only
docker compose restart worker

# Build sandbox image
docker build -f Dockerfile.sandbox -t arap-sandbox:latest .

# Tear down
docker compose down -v
```

---

## Startup Order

```
1. IBM MQ (external — must be reachable at <your-mq-host>:<your-mq-port>)
2. Backend (connects to IBM MQ on startup)
3. Worker (connects to IBM MQ, starts consuming EKYCINDSIT.IN)
4. Frontend (depends_on: backend)
```

---

## Production Considerations

| Concern          | Local Dev          | Production                      |
|------------------|--------------------|---------------------------------|
| HTTPS            | HTTP               | nginx/Caddy reverse proxy + TLS |
| IBM MQ auth      | None (SIT env)     | Channel auth (CHLAUTH) + TLS   |
| Workers          | 1                  | 2-4 (horizontal scale)         |
| Logging          | stdout             | Structured JSON → log aggregator|
| Monitoring       | None               | Prometheus + Grafana            |
| Secrets          | `.env` file        | Azure Key Vault / env injection |
| Container registry| Local build       | ACR / Docker Hub                |
| Orchestration    | Docker Compose     | Kubernetes / Azure Container Apps |

---

## Acceptance Criteria

- [ ] `docker compose up` starts all 3 services (frontend, backend, worker)
- [ ] Frontend accessible at http://localhost:3000
- [ ] Backend accessible at http://localhost:8000
- [ ] IBM MQ reachable at <your-mq-host>:<your-mq-port> before backend/worker start
- [ ] Worker can access Docker socket for sandbox creation
- [ ] Sandbox image builds successfully
- [ ] `docker compose down -v` cleans up everything


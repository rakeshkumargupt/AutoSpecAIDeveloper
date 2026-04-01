# 📋 Spec-Kit — AI Repo Automation Platform (ARAP)

> Spec-driven development approach: **every feature is a spec first, code second.**

## Directory Structure

```
specs/
├── README.md                    ← You are here
├── 00-overview.md               ← Project overview & glossary
├── 01-architecture.md           ← System architecture & component diagram
├── 02-data-models.md            ← All Pydantic/TS models & schemas
├── 03-api-contracts.md          ← OpenAPI-style endpoint specs
├── 04-job-state-machine.md      ← Job lifecycle & transitions
├── 05-landing-page.md           ← Landing page UI spec
├── 06-dashboard.md              ← Dashboard split-screen UI spec
├── 07-terminal-streaming.md     ← SSE + xterm.js streaming spec
├── 08-git-operations.md         ← Clone, branch, commit, push spec
├── 09-repo-analysis.md          ← Repository detection & analysis spec
├── 10-ai-planner.md             ← AI plan generation spec
├── 11-code-modification.md      ← File CRUD execution spec
├── 12-test-execution.md         ← Test runner detection & execution spec
├── 13-pr-creation.md            ← Azure DevOps PR creation spec
├── 14-docker-sandbox.md         ← Container isolation spec
├── 15-security.md               ← PAT handling, encryption, secrets
├── 16-error-handling.md         ← Error taxonomy & recovery strategies
├── 17-config-env.md             ← Environment variables & config spec
├── 18-devops-deployment.md      ← Docker Compose, CI/CD, deployment
└── 19-testing-strategy.md       ← Unit, integration, E2E test plan
```

## How to Use This Spec-Kit

1. **Read `00-overview.md`** first for context and glossary
2. **Each spec is self-contained** — read what you need
3. **Specs reference each other** via `→ See [XX-name.md]`
4. **Implementation order** follows the numbering (dependencies flow down)
5. **Every spec has acceptance criteria** — use them as your DoD

## Spec Status

| #  | Spec                  | Status      |
|----|-----------------------|-------------|
| 00 | Overview              | ✅ Complete |
| 01 | Architecture          | ✅ Complete |
| 02 | Data Models           | ✅ Complete |
| 03 | API Contracts         | ✅ Complete |
| 04 | Job State Machine     | ✅ Complete |
| 05 | Landing Page          | ✅ Complete |
| 06 | Dashboard             | ✅ Complete |
| 07 | Terminal Streaming    | ✅ Complete |
| 08 | Git Operations        | ✅ Complete |
| 09 | Repo Analysis         | ✅ Complete |
| 10 | AI Planner            | ✅ Complete |
| 11 | Code Modification     | ✅ Complete |
| 12 | Test Execution        | ✅ Complete |
| 13 | PR Creation           | ✅ Complete |
| 14 | Docker Sandbox        | ✅ Complete |
| 15 | Security              | ✅ Complete |
| 16 | Error Handling        | ✅ Complete |
| 17 | Config & Env          | ✅ Complete |
| 18 | DevOps & Deployment   | ✅ Complete |
| 19 | Testing Strategy      | ✅ Complete |


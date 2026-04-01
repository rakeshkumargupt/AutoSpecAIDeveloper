# 00 — Project Overview & Glossary

## Project Name
**AI Repo Automation Platform (ARAP)**

## One-Liner
A web app that takes a task description + Azure DevOps repo, generates an AI execution plan, applies code changes with human approval, runs tests, and raises a PR — all with live terminal visibility.

## Core Principles

1. **Spec-first** — Every feature starts as a spec before any code is written
2. **Human-in-the-loop** — No code changes without explicit user approval
3. **Deterministic execution** — AI plans; system executes steps exactly
4. **Isolation** — Every job runs in its own Docker container
5. **Transparency** — Every operation is streamed live to the user

## Glossary

| Term             | Definition                                                              |
|------------------|-------------------------------------------------------------------------|
| **Job**          | A single unit of work: one repo + one task + one PR                     |
| **Job ID**       | UUID v4 identifying a job (`job_<uuid>`)                                |
| **Plan**         | Structured JSON describing file operations the AI proposes              |
| **Step**         | One phase in the job lifecycle (clone, branch, analyze, etc.)           |
| **Worker**       | Background Python process that consumes jobs from IBM MQ queue          |
| **IBM MQ**       | IBM MQ message broker for job queuing, pub/sub log streaming, and approval gates |
| **Sandbox**      | Docker container providing isolated execution for a job                 |
| **PAT**          | Personal Access Token for Azure DevOps authentication                   |
| **SSE**          | Server-Sent Events — one-way server→client streaming over HTTP          |
| **Test Mode**    | User's choice: `NEW` (generate tests), `EXISTING` (run existing), `SKIP` |
| **Feature Branch** | Auto-created branch: `feature/arap-<job_id>`                        |
| **Approval Gate**| Blocking step where user must approve/reject the AI plan                |

## User Personas

### Primary: Solo Developer
- Has an Azure DevOps repo
- Wants to automate repetitive code tasks
- Wants visibility and control over AI-generated changes
- Comfortable reviewing diffs and test results

## Key User Stories

| ID   | As a...   | I want to...                              | So that...                                |
|------|-----------|-------------------------------------------|-------------------------------------------|
| US-1 | Developer | Submit my repo URL and a task description  | The system can analyze and plan changes    |
| US-2 | Developer | See a step-by-step plan before execution   | I can verify the AI's approach             |
| US-3 | Developer | Approve or reject the plan                 | No unwanted changes are made               |
| US-4 | Developer | Watch live terminal output                 | I know exactly what's happening            |
| US-5 | Developer | Stop execution at any time                 | I maintain full control                    |
| US-6 | Developer | Get a PR created automatically             | I save time on boilerplate git operations  |
| US-7 | Developer | Choose test mode (new/existing/skip)       | Testing matches my project needs           |

## References

- → [01-architecture.md](./01-architecture.md) — System design
- → [requirements.md](../project-requirements.md) — Full requirements document


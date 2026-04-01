# 06 — Dashboard UI Spec

> Route: `/dashboard/[jobId]` — Split-screen live execution view.

---

## Layout

```
┌──────────────────────────────────────────────────────────────────┐
│  🚀 ARAP Dashboard    Job: job_a1b2...    ● RUNNING    [← Back] │  ← Header
├─────────────────────────────┬────────────────────────────────────┤
│                             │                                    │
│   EXECUTION TIMELINE        │   TERMINAL OUTPUT                  │
│   (Left Panel - 50%)        │   (Right Panel - 50%)              │
│                             │                                    │
│   ✅ 1. Cloning Repo       │   $ git clone https://dev.azure... │
│      └ 245 files, 12.3s    │   remote: Enumerating objects: 245 │
│                             │   remote: Counting objects: 100%   │
│   ✅ 2. Checking Out       │   Receiving objects: 100%           │
│      └ feature/arap-a1b2   │   $ git checkout -b feature/...    │
│                             │   Switched to a new branch         │
│   ✅ 3. Exploring Repo     │   Analyzing repository...           │
│      └ Python, pytest      │   Detected: Python (pytest)        │
│                             │   Found 245 files (3.2 MB)         │
│   ✅ 4. Generating Plan    │   Generating execution plan...      │
│      └ 3 files, low risk   │   Plan: 3 files, risk=low          │
│                             │                                    │
│   ⏸️ 5. Awaiting Approval  │                                    │
│      ┌──────────────────┐  │                                    │
│      │ [View Plan]      │  │                                    │
│      │ [✅ Approve]     │  │                                    │
│      │ [❌ Reject]      │  │                                    │
│      └──────────────────┘  │                                    │
│                             │                                    │
│   ○ 6. Applying Changes    │   ─────────────────────────────    │
│   ○ 7. Running Tests       │                                    │
│   ○ 8. Committing          │   [🛑 Stop Execution]              │
│   ○ 9. Creating PR         │                                    │
│   ○ 10. Completed          │                                    │
│                             │                                    │
├─────────────────────────────┴────────────────────────────────────┤
│  Created: 10:00 AM  │  Elapsed: 2m 15s  │  Step 5/10           │  ← Footer
└──────────────────────────────────────────────────────────────────┘
```

## Split-Screen Architecture

### Resizable Panels
- Default: 50/50 split
- User-draggable divider (min 30%, max 70%)
- Library: CSS `resize` or `react-resizable-panels`

---

## Left Panel — Execution Timeline

### Component: `ExecutionTimeline`
**File:** `frontend/components/execution-timeline.tsx`

### Step Card Structure

```
[icon] Step N. Label                    [duration]
       └ detail text (expandable)
       └ error text (if failed, red)
       └ action buttons (if approval step)
```

### Step Icons by Status

| Status    | Icon | Color       |
|-----------|------|-------------|
| pending   | `○`  | gray-400    |
| running   | `⟳`  | blue-500 (animated spin) |
| success   | `✅` | green-500   |
| failed    | `❌` | red-500     |
| skipped   | `⏭️` | gray-400    |

### Step 5 — Approval Gate (Special)

When `status === "WAITING_APPROVAL"`, step 5 expands to show:

1. **"View Plan" button** → Opens `PlanViewer` modal/drawer
2. **"Approve" button** → `POST /api/jobs/{id}/approve` with `approved: true`
3. **"Reject" button** → Prompts for feedback → `POST /api/jobs/{id}/approve` with `approved: false`

### Component: `PlanViewer`
**File:** `frontend/components/plan-viewer.tsx`

- Modal or slide-over panel
- Shows plan summary + risk level badge
- List of file operations:
  - CREATE → green badge
  - MODIFY → yellow badge + diff view
  - DELETE → red badge
- Each step shows file path, action, description, reasoning
- Diff rendered with syntax highlighting (e.g., `react-diff-viewer`)

---

## Right Panel — Terminal

### Component: `TerminalPanel`
**File:** `frontend/components/terminal-panel.tsx`

→ See [07-terminal-streaming.md](./07-terminal-streaming.md) for full spec.

**Summary:**
- xterm.js instance
- Dark background (monokai-style)
- Auto-scroll to bottom (toggleable)
- Color-coded log levels
- **Stop Execution** button (fixed bottom-right of panel)

---

## Header Bar

| Element          | Position | Content                          |
|------------------|----------|----------------------------------|
| Logo + Title     | Left     | "🚀 ARAP Dashboard"             |
| Job ID           | Center   | `job_a1b2...` (truncated)        |
| Status Badge     | Center   | Colored pill: RUNNING / COMPLETED / FAILED |
| Back Button      | Right    | Navigate to landing page         |

### Status Badge Colors

| Status      | Color          |
|-------------|----------------|
| RUNNING     | blue           |
| COMPLETED   | green          |
| FAILED      | red            |
| CANCELLED   | gray           |
| WAITING     | yellow/amber   |

---

## Footer Bar

| Element       | Content                           |
|---------------|-----------------------------------|
| Created       | Job creation timestamp            |
| Elapsed       | Live updating elapsed time        |
| Progress      | "Step X/10"                       |

---

## Data Flow

1. On mount: `GET /api/jobs/{jobId}` → populate initial state
2. Connect SSE: `GET /api/jobs/{jobId}/logs`
3. On `step_change` event → update timeline
4. On `log` event → append to terminal
5. On `job_complete` event → show final state
6. Fallback: poll `GET /api/jobs/{jobId}` every 2s if SSE disconnects

## Acceptance Criteria

- [ ] Split-screen renders with 50/50 default
- [ ] Timeline shows all 10 steps with correct icons
- [ ] Running step has animated spinner
- [ ] Approval step shows plan viewer + approve/reject
- [ ] Plan viewer displays file operations with diffs
- [ ] Terminal streams logs in real-time
- [ ] Stop button cancels job and updates UI
- [ ] Header shows live status badge
- [ ] Footer shows live elapsed time
- [ ] SSE reconnects on disconnect


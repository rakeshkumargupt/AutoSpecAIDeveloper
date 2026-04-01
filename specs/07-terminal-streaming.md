# 07 — Terminal Streaming Spec

> Real-time log streaming from worker → IBM MQ Topic → FastAPI SSE → xterm.js.

---

## Architecture

```
┌─────────────┐  MQ PUBLISH  ┌────────────┐  MQ SUBSCRIBE  ┌─────────┐   SSE    ┌─────────┐
│   Worker    │─────────────▶│  IBM MQ    │───────────────▶│ FastAPI │────────▶│ xterm.js│
│ (subprocess)│  ARAP/LOGS/  │  Topic     │                │  /logs  │         │(browser)│
│             │   <job_id>   │            │                │         │         │         │
└─────────────┘              └────────────┘                └─────────┘         └─────────┘
```

## Worker → IBM MQ (Publisher)

### Log Publishing Function

```python
import json
import pymqi
from datetime import datetime, timezone

def publish_log(qmgr, job_id: str, level: str, message: str, step: int | None = None):
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "message": message,
        "step": step,
    }
    topic = pymqi.Topic(qmgr, topic_string=f"ARAP/LOGS/{job_id}")
    topic.open(open_opts=pymqi.CMQC.MQOO_OUTPUT)
    topic.pub(json.dumps(entry).encode("utf-8"))
    topic.close()
```

### Log Levels

| Level    | Usage                              | xterm Color   |
|----------|------------------------------------|---------------|
| `INFO`   | Step transitions, status updates   | White         |
| `WARN`   | Non-fatal issues                   | Yellow        |
| `ERROR`  | Failures, exceptions               | Red           |
| `DEBUG`  | Verbose detail (hidden by default) | Gray          |
| `STDOUT` | Raw subprocess stdout              | Green         |
| `STDERR` | Raw subprocess stderr              | Red (dim)     |

---

## FastAPI → Browser (SSE Endpoint)

### Endpoint: `GET /api/jobs/{job_id}/logs`

```python
from fastapi.responses import StreamingResponse
import asyncio
import pymqi
import threading
import queue

@router.get("/api/jobs/{job_id}/logs")
async def stream_logs(job_id: str):
    async def event_generator():
        log_queue = queue.Queue()

        def mq_subscriber():
            """Background thread: subscribe to IBM MQ topic and relay to queue."""
            qmgr = pymqi.connect(
                settings.ibm_mq_queue_manager,
                settings.ibm_mq_channel,
                settings.ibm_mq_conn_name,
            )
            topic = pymqi.Topic(qmgr, topic_string=f"ARAP/LOGS/{job_id}")
            topic.open(open_opts=pymqi.CMQC.MQOO_INPUT_AS_Q_DEF)
            try:
                while True:
                    try:
                        msg = topic.get(None, pymqi.GMO(Options=pymqi.CMQC.MQGMO_WAIT, WaitInterval=1000))
                        log_queue.put(msg.decode("utf-8"))
                    except pymqi.MQMIError as e:
                        if e.comp == pymqi.CMQC.MQCC_FAILED and e.reason == pymqi.CMQC.MQRC_NO_MSG_AVAILABLE:
                            continue
                        break
            finally:
                topic.close()
                qmgr.disconnect()

        thread = threading.Thread(target=mq_subscriber, daemon=True)
        thread.start()

        heartbeat_counter = 0
        try:
            while True:
                try:
                    data = log_queue.get_nowait()
                    yield f"event: log\ndata: {data}\n\n"
                    heartbeat_counter = 0
                except queue.Empty:
                    heartbeat_counter += 1
                    if heartbeat_counter >= 300:  # 300 * 50ms = 15s
                        yield f"event: heartbeat\ndata: {{}}\n\n"
                        heartbeat_counter = 0
                await asyncio.sleep(0.05)  # 50ms poll
        finally:
            pass  # Thread is daemon, will die with response

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        },
    )
```

### SSE Event Types

| Event          | Data Schema                              | When                    |
|----------------|------------------------------------------|-------------------------|
| `log`          | `LogEntry` JSON                          | Each log line           |
| `step_change`  | `{"step": N, "status": "running"}`       | Step transitions        |
| `job_complete` | `{"status": "...", "pr_url": "..."}`     | Job reaches terminal    |
| `heartbeat`    | `{}`                                     | Every 15s (keep-alive)  |

---

## Browser (xterm.js Client)

### Hook: `useSSE`

```typescript
// hooks/use-sse.ts
export function useSSE(jobId: string) {
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const eventSourceRef = useRef<EventSource | null>(null);

  useEffect(() => {
    const es = new EventSource(`/api/jobs/${jobId}/logs`);

    es.addEventListener("log", (e) => {
      const entry: LogEntry = JSON.parse(e.data);
      setLogs((prev) => [...prev, entry]);
    });

    es.addEventListener("step_change", (e) => { /* update step state */ });
    es.addEventListener("job_complete", (e) => { /* close connection */ });
    es.onerror = () => { /* reconnect after 3s */ };

    eventSourceRef.current = es;
    return () => es.close();
  }, [jobId]);

  return { logs, stop: () => eventSourceRef.current?.close() };
}
```

### xterm.js Configuration

```typescript
import { Terminal } from "xterm";
import { FitAddon } from "xterm-addon-fit";
import { SearchAddon } from "xterm-addon-search";

const term = new Terminal({
  theme: {
    background: "#1e1e2e",    // Dark background
    foreground: "#cdd6f4",    // Light text
    cursor: "#f5e0dc",
    green: "#a6e3a1",         // STDOUT
    red: "#f38ba8",           // ERROR/STDERR
    yellow: "#f9e2af",        // WARN
    white: "#cdd6f4",         // INFO
    brightBlack: "#585b70",   // DEBUG
  },
  fontSize: 13,
  fontFamily: "'JetBrains Mono', 'Fira Code', monospace",
  cursorBlink: false,
  disableStdin: true,          // Read-only terminal
  scrollback: 10000,
});
```

### Log Rendering

```typescript
function writeLog(term: Terminal, entry: LogEntry) {
  const colors = {
    INFO:   "\x1b[37m",    // white
    WARN:   "\x1b[33m",    // yellow
    ERROR:  "\x1b[31m",    // red
    DEBUG:  "\x1b[90m",    // gray
    STDOUT: "\x1b[32m",    // green
    STDERR: "\x1b[31;2m",  // dim red
  };
  const reset = "\x1b[0m";
  const color = colors[entry.level] || colors.INFO;
  const time = new Date(entry.timestamp).toLocaleTimeString();

  term.writeln(`${color}[${time}] ${entry.message}${reset}`);
}
```

---

## Stop/Cancel Button

- **Position:** Fixed bottom-right of terminal panel
- **Label:** "🛑 Stop Execution"
- **Action:** `POST /api/jobs/{jobId}/stop`
- **Behavior:**
  1. Show confirmation dialog
  2. On confirm: call stop API
  3. Write `[CANCELLED] Execution stopped by user` to terminal
  4. Disable button, show "Cancelled" state

---

## Reconnection Strategy

```
On SSE disconnect:
  1. Wait 3 seconds
  2. Reconnect to SSE
  3. GET /api/jobs/{id} to sync missed state
  4. If 3 consecutive failures → show "Connection lost" banner
  5. Show manual "Reconnect" button
```

## Performance Requirements

| Metric                     | Target     |
|----------------------------|------------|
| Log delivery latency       | < 100ms    |
| SSE reconnection time      | < 5s       |
| xterm render (1000 lines)  | < 16ms     |
| Max scrollback buffer      | 10,000 lines |
| Heartbeat interval         | 15s        |

## Acceptance Criteria

- [ ] Logs appear in terminal within 100ms of worker emission
- [ ] Color-coded by log level
- [ ] Terminal auto-scrolls (user can scroll up to pause)
- [ ] Stop button cancels job with confirmation
- [ ] SSE reconnects automatically on disconnect
- [ ] Heartbeat keeps connection alive through proxies
- [ ] Search addon allows finding text in terminal


"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { apiClient } from "@/lib/api-client";
import type { LogEntry } from "@/lib/types";

interface UseSSEOptions {
  onLog: (entry: LogEntry) => void;
  onStepChange: (step: number, status: string) => void;
  onComplete: (data: unknown) => void;
}

export function useSSE(jobId: string, { onLog, onStepChange, onComplete }: UseSSEOptions) {
  const [connected, setConnected] = useState(false);
  const esRef = useRef<EventSource | null>(null);
  const attemptsRef = useRef(0);
  const reconnectTimerRef = useRef<NodeJS.Timeout | null>(null);
  const disconnectedRef = useRef(false);

  const onLogRef = useRef(onLog);
  const onStepChangeRef = useRef(onStepChange);
  const onCompleteRef = useRef(onComplete);
  onLogRef.current = onLog;
  onStepChangeRef.current = onStepChange;
  onCompleteRef.current = onComplete;

  const connect = useCallback(() => {
    if (disconnectedRef.current || !jobId) return;

    const url = apiClient.getLogStreamUrl(jobId);
    const es = new EventSource(url);
    esRef.current = es;

    es.onopen = () => {
      setConnected(true);
      attemptsRef.current = 0;
    };

    es.addEventListener("log", (e: MessageEvent) => {
      try {
        const entry: LogEntry = JSON.parse(e.data);
        onLogRef.current(entry);
      } catch {
        // ignore parse errors
      }
    });

    es.addEventListener("step_change", (e: MessageEvent) => {
      try {
        const data = JSON.parse(e.data);
        onStepChangeRef.current(data.step, data.status);
      } catch {
        // ignore parse errors
      }
    });

    es.addEventListener("job_complete", (e: MessageEvent) => {
      try {
        const data = JSON.parse(e.data);
        onCompleteRef.current(data);
      } catch {
        onCompleteRef.current(null);
      }
      es.close();
      setConnected(false);
    });

    es.addEventListener("heartbeat", () => {
      // keep-alive, no action needed
    });

    es.onerror = () => {
      es.close();
      setConnected(false);

      if (!disconnectedRef.current && attemptsRef.current < 3) {
        attemptsRef.current += 1;
        reconnectTimerRef.current = setTimeout(connect, 3000);
      }
    };
  }, [jobId]);

  useEffect(() => {
    if (!jobId) return;
    disconnectedRef.current = false;
    connect();

    return () => {
      disconnectedRef.current = true;
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
      if (esRef.current) {
        esRef.current.close();
        esRef.current = null;
      }
      setConnected(false);
    };
  }, [jobId, connect]);

  const disconnect = useCallback(() => {
    disconnectedRef.current = true;
    if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
    if (esRef.current) {
      esRef.current.close();
      esRef.current = null;
    }
    setConnected(false);
  }, []);

  return { connected, disconnect };
}

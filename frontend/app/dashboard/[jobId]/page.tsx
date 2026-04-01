"use client";

import { useParams, useRouter } from "next/navigation";
import { useState, useEffect, useCallback } from "react";
import { useJobStatus } from "@/hooks/use-job-status";
import { useSSE } from "@/hooks/use-sse";
import { ExecutionTimeline } from "@/components/execution-timeline";
import { TerminalPanel } from "@/components/terminal-panel";
import { PlanViewer } from "@/components/plan-viewer";
import { StatusBadge } from "@/components/status-badge";
import { apiClient } from "@/lib/api-client";
import type { LogEntry, StepInfo } from "@/lib/types";

const TERMINAL_STATUSES = new Set([
  "COMPLETED",
  "FAILED",
  "CANCELLED",
  "REJECTED",
  "TIMED_OUT",
  "TEST_FAILED",
]);

function useElapsedTime(startTime: string | null): string {
  const [elapsed, setElapsed] = useState("0s");

  useEffect(() => {
    if (!startTime) return;
    const start = new Date(startTime).getTime();

    const tick = () => {
      const secs = Math.floor((Date.now() - start) / 1000);
      if (secs < 60) setElapsed(`${secs}s`);
      else if (secs < 3600) setElapsed(`${Math.floor(secs / 60)}m ${secs % 60}s`);
      else setElapsed(`${Math.floor(secs / 3600)}h ${Math.floor((secs % 3600) / 60)}m`);
    };

    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [startTime]);

  return elapsed;
}

export default function DashboardPage() {
  const params = useParams();
  const router = useRouter();
  const jobId = params.jobId as string;

  const { job, loading } = useJobStatus(jobId);
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [showPlan, setShowPlan] = useState(false);
  const [isStopped, setIsStopped] = useState(false);

  const elapsed = useElapsedTime(job?.created_at ?? null);

  const handleLog = useCallback((entry: LogEntry) => {
    setLogs((prev: LogEntry[]) => [...prev, entry]);
  }, []);

  const handleStepChange = useCallback((_step: number, _status: string) => {
    // job polling handles step updates via useJobStatus
  }, []);

  const handleComplete = useCallback(() => {
    setIsStopped(true);
  }, []);

  const { connected } = useSSE(jobId, {
    onLog: handleLog,
    onStepChange: handleStepChange,
    onComplete: handleComplete,
  });

  // Auto-show plan viewer when waiting for approval
  useEffect(() => {
    if (job?.status === "WAITING_APPROVAL") {
      setShowPlan(true);
    }
  }, [job?.status]);

  // Mark stopped when terminal state reached
  useEffect(() => {
    if (job && TERMINAL_STATUSES.has(job.status)) {
      setIsStopped(true);
    }
  }, [job?.status]);

  const handleApprove = () => {
    setShowPlan(false);
  };

  const handleReject = (_feedback: string) => {
    setShowPlan(false);
    router.push("/");
  };

  const handleStop = async () => {
    try {
      await apiClient.stopJob(jobId);
      setIsStopped(true);
    } catch (err) {
      console.error("Stop failed:", err);
    }
  };

  const steps: StepInfo[] = job?.steps ?? [];
  const currentStep = steps.filter((s) => s.status !== "pending").length;

  if (loading && !job) {
    return (
      <div className="min-h-screen bg-gray-950 flex items-center justify-center">
        <div className="flex items-center gap-3 text-gray-400">
          <span className="inline-block w-6 h-6 border-2 border-blue-400 border-t-transparent rounded-full animate-spin" />
          Loading job...
        </div>
      </div>
    );
  }

  const isCompleted = job?.status === "COMPLETED";

  return (
    <div className="min-h-screen bg-gray-950 flex flex-col">
      {/* Header */}
      <header className="bg-gray-900 border-b border-gray-700 px-6 py-3 flex items-center gap-4">
        <button
          onClick={() => router.push("/")}
          className="text-gray-400 hover:text-white text-sm transition-colors"
        >
          ← New Job
        </button>
        <span className="text-gray-600">|</span>
        <span className="text-white font-semibold text-sm">🚀 ARAP</span>
        <span className="text-gray-600">|</span>
        <span className="text-gray-400 font-mono text-xs">
          {jobId.slice(0, 8)}…{jobId.slice(-4)}
        </span>
        {job && <StatusBadge status={job.status} />}
        {connected && !isCompleted && (
          <span className="ml-auto flex items-center gap-1.5 text-xs text-green-400">
            <span className="w-1.5 h-1.5 rounded-full bg-green-400 inline-block" />
            Live
          </span>
        )}
        {job?.status === "WAITING_APPROVAL" && (
          <button
            onClick={() => setShowPlan(true)}
            className="ml-auto px-3 py-1.5 bg-yellow-600 hover:bg-yellow-700 text-white text-xs font-semibold rounded-lg transition-colors"
          >
            📋 View Plan
          </button>
        )}
        {job?.pr_url && (
          <a
            href={job.pr_url}
            target="_blank"
            rel="noopener noreferrer"
            className={`ml-auto flex items-center gap-2 px-4 py-1.5 text-white text-xs font-semibold rounded-lg transition-colors ${
              isCompleted
                ? "bg-green-600 hover:bg-green-500 ring-2 ring-green-400 ring-offset-1 ring-offset-gray-900 animate-pulse"
                : "bg-green-700 hover:bg-green-600"
            }`}
          >
            🔗 Open Pull Request ↗
          </a>
        )}
      </header>

      {/* PR Success Banner — shown when job completed with a PR */}
      {isCompleted && job?.pr_url && (
        <div className="bg-green-950 border-b border-green-700 px-6 py-4 flex items-center gap-4">
          <div className="flex items-center gap-3 flex-1 min-w-0">
            <span className="text-2xl">🎉</span>
            <div className="min-w-0">
              <p className="text-green-300 font-semibold text-sm">
                Draft Pull Request Created Successfully!
                <span className="ml-2 px-1.5 py-0.5 bg-gray-700 text-gray-300 text-xs rounded font-normal">
                  Draft
                </span>
              </p>
              <a
                href={job.pr_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-green-400 hover:text-green-200 text-xs font-mono underline underline-offset-2 truncate block"
              >
                {job.pr_url}
              </a>
            </div>
          </div>
          <a
            href={job.pr_url}
            target="_blank"
            rel="noopener noreferrer"
            className="flex-shrink-0 px-5 py-2 bg-green-600 hover:bg-green-500 text-white text-sm font-bold rounded-lg transition-colors shadow-lg shadow-green-900"
          >
            Open PR ↗
          </a>
        </div>
      )}

      {/* Main split-screen */}
      <div className="flex flex-1 overflow-hidden" style={{ height: "calc(100vh - 96px)" }}>
        {/* Left: Timeline */}
        <div className="w-1/2 border-r border-gray-700 overflow-y-auto">
          <ExecutionTimeline
            steps={steps}
            currentStatus={job?.status ?? "CREATED"}
            jobId={jobId}
            onApprove={handleApprove}
            onReject={handleReject}
            prUrl={job?.pr_url}
          />
        </div>

        {/* Right: Terminal */}
        <div className="w-1/2 flex flex-col overflow-hidden">
          <TerminalPanel
            jobId={jobId}
            logs={logs}
            onStop={handleStop}
            isStopped={isStopped}
          />
        </div>
      </div>

      {/* Footer */}
      <footer className="bg-gray-900 border-t border-gray-700 px-6 py-2 flex items-center gap-6 text-xs text-gray-500">
        {job && (
          <>
            <span>
              Created: {new Date(job.created_at).toLocaleString()}
            </span>
            <span>Elapsed: {elapsed}</span>
            <span>
              Step {currentStep}/{steps.length || 10}
            </span>
            {job.error_message && (
              <span className="text-red-400 truncate max-w-xs">{job.error_message}</span>
            )}
          </>
        )}
      </footer>

      {/* Plan Viewer Modal */}
      {showPlan && (
        <PlanViewer
          jobId={jobId}
          onApprove={handleApprove}
          onReject={handleReject}
        />
      )}
    </div>
  );
}

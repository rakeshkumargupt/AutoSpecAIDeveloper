"use client";

import React, { useState, useEffect, useRef } from "react";
import { apiClient } from "@/lib/api-client";
import type { StepInfo, JobStatus } from "@/lib/types";

interface ExecutionTimelineProps {
  steps: StepInfo[];
  currentStatus: JobStatus;
  jobId: string;
  onApprove: () => void;
  onReject: (feedback: string) => void;
  prUrl?: string | null;
}

function StepIcon({ status }: { status: StepInfo["status"] }) {
  if (status === "running") {
    return (
      <span className="inline-block w-5 h-5 border-2 border-blue-400 border-t-transparent rounded-full animate-spin" />
    );
  }
  if (status === "success") return <span className="text-green-400 text-lg">✅</span>;
  if (status === "failed") return <span className="text-red-400 text-lg">❌</span>;
  return <span className="text-gray-500 text-lg">○</span>;
}

export function ExecutionTimeline({
  steps,
  currentStatus,
  jobId,
  onApprove,
  onReject,
  prUrl,
}: ExecutionTimelineProps) {
  const [expandedStep, setExpandedStep] = useState<number | null>(null);
  const [rejectFeedback, setRejectFeedback] = useState("");
  const [showRejectInput, setShowRejectInput] = useState(false);
  const [approving, setApproving] = useState(false);
  const runningRef = useRef<HTMLDivElement | null>(null);

  const isWaitingApproval = currentStatus === "WAITING_APPROVAL";

  useEffect(() => {
    if (runningRef.current) {
      runningRef.current.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }, [steps]);

  const handleApproveClick = async () => {
    setApproving(true);
    try {
      await apiClient.approvePlan(jobId, { approved: true });
      onApprove();
    } catch (err) {
      console.error("Approve failed:", err);
    } finally {
      setApproving(false);
    }
  };

  const handleReject = async () => {
    if (showRejectInput) {
      try {
        await apiClient.approvePlan(jobId, { approved: false, feedback: rejectFeedback });
        onReject(rejectFeedback);
      } catch (err) {
        console.error("Reject failed:", err);
      }
      setShowRejectInput(false);
      setRejectFeedback("");
    } else {
      setShowRejectInput(true);
    }
  };

  return (
    <div className="flex flex-col h-full overflow-y-auto p-4 space-y-2">
      <h2 className="text-lg font-semibold text-white mb-2">Execution Timeline</h2>
      {steps.map((step, idx) => {
        const isRunning = step.status === "running";
        const isApprovalStep = isWaitingApproval && idx === 4; // step 5 (0-indexed 4)

        return (
          <div
            key={idx}
            ref={isRunning ? runningRef : null}
            className={`rounded-lg border p-3 cursor-pointer transition-colors ${
              isRunning
                ? "border-blue-500 bg-blue-950/40"
                : step.status === "success"
                ? "border-green-700 bg-green-950/20"
                : step.status === "failed"
                ? "border-red-700 bg-red-950/20"
                : "border-gray-700 bg-gray-900"
            }`}
            onClick={() => setExpandedStep(expandedStep === idx ? null : idx)}
          >
            <div className="flex items-center gap-3">
              <StepIcon status={step.status} />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-white truncate">{step.label}</p>
                {step.duration_seconds != null && (
                  <p className="text-xs text-gray-400">{step.duration_seconds.toFixed(1)}s</p>
                )}
              </div>
              <span className="text-gray-500 text-xs">{idx + 1}/10</span>
            </div>

            {expandedStep === idx && (
              <div className="mt-2 pt-2 border-t border-gray-700 space-y-1">
                {step.started_at && (
                  <p className="text-xs text-gray-400">
                    Started: {new Date(step.started_at).toLocaleTimeString()}
                  </p>
                )}
                {step.completed_at && (
                  <p className="text-xs text-gray-400">
                    Completed: {new Date(step.completed_at).toLocaleTimeString()}
                  </p>
                )}
                {step.error && (
                  <p className="text-xs text-red-400 mt-1">{step.error}</p>
                )}
              </div>
            )}

            {isApprovalStep && (
              <div className="mt-3 pt-3 border-t border-yellow-700 space-y-2">
                <p className="text-xs text-yellow-300 font-medium">⏳ Awaiting your approval</p>
                <div className="flex gap-2 flex-wrap">
                  <button
                    onClick={(e) => { e.stopPropagation(); handleApproveClick(); }}
                    disabled={approving}
                    className="px-3 py-1.5 bg-green-600 hover:bg-green-700 disabled:opacity-50 text-white text-xs font-semibold rounded-lg transition-colors"
                  >
                    {approving ? "Approving…" : "✅ Approve"}
                  </button>
                  <button
                    onClick={(e) => { e.stopPropagation(); handleReject(); }}
                    className="px-3 py-1.5 bg-red-600 hover:bg-red-700 text-white text-xs font-semibold rounded-lg transition-colors"
                  >
                    ❌ {showRejectInput ? "Confirm Reject" : "Reject"}
                  </button>
                </div>
                {showRejectInput && (
                  <div onClick={(e) => e.stopPropagation()}>
                    <textarea
                      value={rejectFeedback}
                      onChange={(e) => setRejectFeedback(e.target.value)}
                      placeholder="Reason for rejection (optional)..."
                      className="w-full bg-gray-800 border border-gray-600 rounded-lg px-3 py-2 text-white text-xs resize-none h-20"
                    />
                  </div>
                )}
              </div>
            )}
          </div>
        );
      })}

      {steps.length === 0 && (
        <div className="text-gray-500 text-sm text-center py-8">No steps yet...</div>
      )}

      {/* PR Completion Card */}
      {currentStatus === "COMPLETED" && prUrl && (
        <div className="rounded-xl border-2 border-green-500 bg-green-950/50 p-4 mt-2">
          <div className="flex items-start gap-3">
            <span className="text-2xl mt-0.5">🎉</span>
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 mb-1">
                <p className="text-green-300 font-bold text-sm">
                  All steps complete — Draft PR is live!
                </p>
                <span className="px-1.5 py-0.5 bg-gray-700 text-gray-300 text-xs rounded">
                  Draft
                </span>
              </div>
              <p className="text-green-500 text-xs font-mono truncate mb-3">{prUrl}</p>
              <a
                href={prUrl}
                target="_blank"
                rel="noopener noreferrer"
                onClick={(e) => e.stopPropagation()}
                className="inline-flex items-center gap-2 px-4 py-2 bg-green-600 hover:bg-green-500 text-white text-xs font-bold rounded-lg transition-colors"
              >
                🔗 Open Pull Request ↗
              </a>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

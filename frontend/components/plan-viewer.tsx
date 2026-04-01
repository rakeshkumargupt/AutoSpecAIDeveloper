"use client";

import { useEffect, useState, useRef } from "react";
import { apiClient } from "@/lib/api-client";
import type { Plan, FileAction, RiskLevel, EditPair, PlanStep } from "@/lib/types";

interface PlanViewerProps {
  jobId: string;
  onApprove: () => void;
  onReject: (feedback: string) => void;
}

// ---------------------------------------------------------------------------
// Small presentational components
// ---------------------------------------------------------------------------

function RiskBadge({ level }: { level: RiskLevel | undefined }) {
  const cfg: Record<RiskLevel, { cls: string; icon: string }> = {
    low:    { cls: "bg-green-900/60 text-green-300 border border-green-700",    icon: "🟢" },
    medium: { cls: "bg-yellow-900/60 text-yellow-300 border border-yellow-700", icon: "🟡" },
    high:   { cls: "bg-red-900/60 text-red-300 border border-red-700",          icon: "🔴" },
  };
  const safe: RiskLevel = level && level in cfg ? level : "low";
  return (
    <span className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold ${cfg[safe].cls}`}>
      {cfg[safe].icon} {safe.toUpperCase()} RISK
    </span>
  );
}

function ActionBadge({ action }: { action: FileAction | undefined }) {
  const cfg: Record<FileAction, string> = {
    CREATE: "bg-emerald-900/70 text-emerald-300 border border-emerald-700",
    MODIFY: "bg-amber-900/70 text-amber-300 border border-amber-700",
    DELETE: "bg-red-900/70 text-red-300 border border-red-700",
  };
  const safe: FileAction = action && action in cfg ? action : "MODIFY";
  const icons: Record<FileAction, string> = { CREATE: "✚", MODIFY: "✎", DELETE: "✕" };
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold tracking-wide ${cfg[safe]}`}>
      {icons[safe]} {safe}
    </span>
  );
}

function FileIcon({ path }: { path: string }) {
  const ext = path.split(".").pop()?.toLowerCase() ?? "";
  const icons: Record<string, string> = {
    ts: "🔷", tsx: "⚛️", js: "🟨", jsx: "⚛️",
    py: "🐍", java: "☕", go: "🐹", rs: "🦀",
    json: "📋", yaml: "📄", yml: "📄", md: "📝",
    css: "🎨", html: "🌐", sql: "🗄️", sh: "⚙️",
  };
  return <span className="text-sm select-none">{icons[ext] ?? "📄"}</span>;
}

function EditBlock({ edit, idx }: { edit: EditPair; idx: number }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="border border-gray-700 rounded-lg overflow-hidden text-xs">
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center gap-2 px-3 py-2 bg-gray-800 hover:bg-gray-750 text-left"
      >
        <span className="text-gray-500 font-mono">#{idx + 1}</span>
        <span className="text-gray-400 flex-1 truncate font-mono">
          {edit.old_text.split("\n")[0].trim().slice(0, 80)}…
        </span>
        <span className="text-gray-600">{open ? "▲" : "▼"}</span>
      </button>
      {open && (
        <div className="divide-y divide-gray-800">
          <div className="bg-red-950/30 p-3">
            <div className="flex items-center gap-2 mb-1">
              <span className="text-red-500 font-bold text-[10px] tracking-widest">REMOVE</span>
            </div>
            <pre className="text-red-300 whitespace-pre-wrap break-all leading-relaxed">{edit.old_text}</pre>
          </div>
          <div className="bg-green-950/30 p-3">
            <div className="flex items-center gap-2 mb-1">
              <span className="text-green-500 font-bold text-[10px] tracking-widest">ADD</span>
            </div>
            <pre className="text-green-300 whitespace-pre-wrap break-all leading-relaxed">{edit.new_text}</pre>
          </div>
        </div>
      )}
    </div>
  );
}

function StepCard({ step, isSelected, onClick }: {
  step: PlanStep & { step_id?: number };
  isSelected: boolean;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      className={`w-full text-left flex items-center gap-3 px-3 py-2.5 rounded-lg transition-all ${
        isSelected
          ? "bg-blue-900/40 border border-blue-600"
          : "bg-gray-800/50 border border-gray-700 hover:border-gray-500"
      }`}
    >
      <FileIcon path={step.file_path} />
      <div className="flex-1 min-w-0">
        <p className="text-xs font-mono text-gray-200 truncate">{step.file_path}</p>
        <p className="text-[10px] text-gray-500 truncate mt-0.5">{step.description}</p>
      </div>
      <ActionBadge action={step.action} />
    </button>
  );
}

// ---------------------------------------------------------------------------
// Main modal — view states: "plan" | "refine" | "regenerating" | "reject"
// ---------------------------------------------------------------------------

type ViewState = "plan" | "refine" | "regenerating" | "reject";

export function PlanViewer({ jobId, onApprove, onReject }: PlanViewerProps) {
  const [plan, setPlan]           = useState<Plan | null>(null);
  const [loading, setLoading]     = useState(true);
  const [error, setError]         = useState<string | null>(null);
  const [view, setView]           = useState<ViewState>("plan");
  const [selectedIdx, setSelectedIdx] = useState<number>(0);
  const [refineText, setRefineText]   = useState("");
  const [rejectText, setRejectText]   = useState("");
  const [submitting, setSubmitting]   = useState(false);
  const refineRef = useRef<HTMLTextAreaElement>(null);

  const fetchPlan = () => {
    setLoading(true);
    setError(null);
    apiClient
      .getPlan(jobId)
      .then((p) => { setPlan(p); setSelectedIdx(0); })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchPlan(); }, [jobId]);

  // Focus refine textarea when switching to refine view
  useEffect(() => {
    if (view === "refine") setTimeout(() => refineRef.current?.focus(), 50);
  }, [view]);

  const steps = plan?.steps ?? [];
  const selectedStep = steps[selectedIdx] ?? null;
  const totalEdits = steps.reduce((n, s) => n + (s.edits?.length ?? 0), 0);

  // ---- Actions ----

  const handleApprove = async () => {
    setSubmitting(true);
    try {
      await apiClient.approvePlan(jobId, { approved: true });
      onApprove();
    } finally {
      setSubmitting(false);
    }
  };

  const handleRefine = async () => {
    setSubmitting(true);
    try {
      await apiClient.refineJob(jobId, { additional_instructions: refineText.trim() });
      setView("regenerating");
      setRefineText("");
      // Poll until the plan is refreshed (status back to WAITING_APPROVAL)
      const poll = setInterval(async () => {
        try {
          const job = await apiClient.getJob(jobId);
          if (job.status === "WAITING_APPROVAL") {
            clearInterval(poll);
            fetchPlan();
            setView("plan");
          }
        } catch { /* keep polling */ }
      }, 2000);
    } finally {
      setSubmitting(false);
    }
  };

  const handleReject = async () => {
    setSubmitting(true);
    try {
      await apiClient.approvePlan(jobId, { approved: false, feedback: rejectText.trim() });
      onReject(rejectText.trim());
    } finally {
      setSubmitting(false);
    }
  };

  // ---------------------------------------------------------------------------
  // Render
  // ---------------------------------------------------------------------------

  return (
    <div className="fixed inset-0 bg-black/85 backdrop-blur-sm z-50 flex items-center justify-center p-4">
      <div className="bg-gray-900 border border-gray-700 rounded-2xl w-full max-w-5xl shadow-2xl flex flex-col"
           style={{ height: "min(90vh, 780px)" }}>

        {/* ── Header ── */}
        <div className="flex items-center gap-3 px-6 py-4 border-b border-gray-700 flex-shrink-0">
          <div className="flex items-center gap-2 flex-1 min-w-0">
            <span className="text-xl">📋</span>
            <div>
              <h2 className="text-white font-bold text-base leading-tight">AI Execution Plan</h2>
              {plan && (
                <p className="text-gray-500 text-xs mt-0.5">
                  {steps.length} file{steps.length !== 1 ? "s" : ""} · {totalEdits} edit{totalEdits !== 1 ? "s" : ""}
                  {plan.languages_detected && plan.languages_detected.length > 0 && (
                    <> · {plan.languages_detected.join(", ")}</>
                  )}
                </p>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2 flex-shrink-0">
            {plan && <RiskBadge level={plan.risk_level ?? undefined} />}
            {view !== "plan" && view !== "regenerating" && (
              <button
                onClick={() => setView("plan")}
                className="text-gray-500 hover:text-white text-lg transition-colors px-1"
                title="Back to plan"
              >
                ←
              </button>
            )}
          </div>
        </div>

        {/* ── Body ── */}
        <div className="flex-1 overflow-hidden flex flex-col">

          {/* Loading */}
          {loading && (
            <div className="flex-1 flex items-center justify-center gap-3 text-gray-400">
              <span className="w-5 h-5 border-2 border-blue-400 border-t-transparent rounded-full animate-spin" />
              Fetching plan…
            </div>
          )}

          {/* Error */}
          {!loading && error && (
            <div className="flex-1 flex items-center justify-center">
              <div className="text-center space-y-3">
                <p className="text-red-400">⚠️ {error}</p>
                <button onClick={fetchPlan} className="text-blue-400 text-sm hover:underline">Retry</button>
              </div>
            </div>
          )}

          {/* Regenerating spinner */}
          {view === "regenerating" && (
            <div className="flex-1 flex flex-col items-center justify-center gap-4 text-gray-300">
              <span className="w-10 h-10 border-4 border-blue-500 border-t-transparent rounded-full animate-spin" />
              <p className="font-semibold">Regenerating plan with your instructions…</p>
              <p className="text-gray-500 text-sm">This usually takes 30–90 seconds</p>
            </div>
          )}

          {/* Reject view */}
          {view === "reject" && !loading && (
            <div className="flex-1 flex flex-col justify-center px-8 py-6 space-y-4 max-w-xl mx-auto w-full">
              <div className="text-center space-y-1">
                <p className="text-xl">🚫</p>
                <p className="text-white font-semibold">Reject this plan?</p>
                <p className="text-gray-400 text-sm">The job will be cancelled and you'll be returned to the home page.</p>
              </div>
              <textarea
                value={rejectText}
                onChange={(e) => setRejectText(e.target.value)}
                placeholder="Optional: describe what's wrong or what you'd like changed…"
                className="w-full bg-gray-800 border border-gray-600 focus:border-red-500 rounded-xl px-4 py-3 text-white text-sm resize-none h-28 focus:outline-none transition-colors"
              />
              <div className="flex gap-3">
                <button
                  onClick={() => setView("plan")}
                  className="flex-1 px-4 py-2.5 bg-gray-700 hover:bg-gray-600 text-white text-sm font-semibold rounded-xl transition-colors"
                >
                  ← Back to Plan
                </button>
                <button
                  onClick={handleReject}
                  disabled={submitting}
                  className="flex-1 px-4 py-2.5 bg-red-600 hover:bg-red-500 disabled:opacity-50 text-white text-sm font-semibold rounded-xl transition-colors"
                >
                  {submitting ? "Rejecting…" : "Confirm Reject"}
                </button>
              </div>
            </div>
          )}

          {/* Refine view */}
          {view === "refine" && !loading && (
            <div className="flex-1 flex flex-col justify-center px-8 py-6 space-y-5 max-w-2xl mx-auto w-full">
              <div className="space-y-1">
                <p className="text-white font-bold text-base">✨ Refine the Plan</p>
                <p className="text-gray-400 text-sm">
                  Add extra instructions to make the generated code more specific.
                  The AI will re-read the repository and produce a new plan.
                </p>
              </div>

              {/* Current plan summary reminder */}
              {plan?.summary && (
                <div className="bg-gray-800/60 border border-gray-700 rounded-xl px-4 py-3">
                  <p className="text-[10px] text-gray-500 uppercase tracking-widest mb-1">Current plan summary</p>
                  <p className="text-gray-300 text-sm">{plan.summary}</p>
                </div>
              )}

              <div className="space-y-2">
                <label className="text-xs text-gray-400 font-medium">Additional instructions</label>
                <textarea
                  ref={refineRef}
                  value={refineText}
                  onChange={(e) => setRefineText(e.target.value)}
                  placeholder='e.g. "Add error handling for null values in the payment service"&#10;"Use the existing Logger class instead of System.out.println"&#10;"Follow the coding style in CustomerService.java"'
                  className="w-full bg-gray-800 border border-gray-600 focus:border-blue-500 rounded-xl px-4 py-3 text-white text-sm resize-none h-36 focus:outline-none transition-colors placeholder-gray-600"
                />
                <p className="text-[10px] text-gray-600">
                  Tip: be specific — mention file names, class names, patterns or constraints you want applied.
                </p>
              </div>

              <div className="flex gap-3">
                <button
                  onClick={() => setView("plan")}
                  className="flex-1 px-4 py-2.5 bg-gray-700 hover:bg-gray-600 text-white text-sm font-semibold rounded-xl transition-colors"
                >
                  ← Back to Plan
                </button>
                <button
                  onClick={() => { setRefineText(""); handleApprove(); }}
                  disabled={submitting}
                  className="px-4 py-2.5 bg-green-700 hover:bg-green-600 disabled:opacity-50 text-white text-sm font-semibold rounded-xl transition-colors whitespace-nowrap"
                >
                  ✅ Approve As-Is
                </button>
                <button
                  onClick={handleRefine}
                  disabled={submitting || !refineText.trim()}
                  className="flex-1 px-4 py-2.5 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-sm font-semibold rounded-xl transition-colors"
                >
                  {submitting ? "Requesting…" : "🔄 Regenerate Plan"}
                </button>
              </div>
            </div>
          )}

          {/* ── Main plan view ── */}
          {view === "plan" && !loading && !error && plan && (
            <div className="flex-1 overflow-hidden flex">

              {/* Left sidebar — summary + file list */}
              <div className="w-72 flex-shrink-0 border-r border-gray-700 flex flex-col overflow-hidden">

                {/* Summary */}
                <div className="px-4 py-3 border-b border-gray-700/50 bg-gray-800/30">
                  <p className="text-[10px] text-gray-500 uppercase tracking-widest mb-1.5">Summary</p>
                  <p className="text-gray-300 text-xs leading-relaxed">{plan.summary ?? "No summary."}</p>
                </div>

                {/* Stats row */}
                <div className="grid grid-cols-3 divide-x divide-gray-700 border-b border-gray-700 bg-gray-800/20 flex-shrink-0">
                  {[
                    { label: "Files", value: steps.length },
                    { label: "Edits", value: totalEdits },
                    { label: "Risk",  value: (plan.risk_level ?? "low").toUpperCase() },
                  ].map(({ label, value }) => (
                    <div key={label} className="flex flex-col items-center py-2.5">
                      <span className="text-white font-bold text-sm">{value}</span>
                      <span className="text-gray-500 text-[10px]">{label}</span>
                    </div>
                  ))}
                </div>

                {/* File list */}
                <div className="flex-1 overflow-y-auto p-3 space-y-1.5">
                  <p className="text-[10px] text-gray-500 uppercase tracking-widest px-1 mb-2">Changed Files</p>
                  {steps.map((step, idx) => (
                    <StepCard
                      key={idx}
                      step={step}
                      isSelected={selectedIdx === idx}
                      onClick={() => setSelectedIdx(idx)}
                    />
                  ))}
                </div>
              </div>

              {/* Right panel — selected file detail */}
              <div className="flex-1 flex flex-col overflow-hidden">
                {selectedStep ? (
                  <>
                    {/* File header */}
                    <div className="flex items-center gap-3 px-5 py-3 border-b border-gray-700 bg-gray-800/30 flex-shrink-0">
                      <FileIcon path={selectedStep.file_path} />
                      <div className="flex-1 min-w-0">
                        <p className="text-white font-mono text-sm font-semibold truncate">{selectedStep.file_path}</p>
                        <p className="text-gray-400 text-xs mt-0.5">{selectedStep.description}</p>
                      </div>
                      <ActionBadge action={selectedStep.action} />
                    </div>

                    {/* File detail scroll */}
                    <div className="flex-1 overflow-y-auto px-5 py-4 space-y-4 text-xs">

                      {/* Reasoning */}
                      {selectedStep.reasoning && (
                        <div className="bg-blue-950/30 border border-blue-800/50 rounded-xl px-4 py-3">
                          <p className="text-[10px] text-blue-400 uppercase tracking-widest mb-1">AI Reasoning</p>
                          <p className="text-blue-200 leading-relaxed">{selectedStep.reasoning}</p>
                        </div>
                      )}

                      {/* Edits — search/replace */}
                      {selectedStep.edits && selectedStep.edits.length > 0 && (
                        <div className="space-y-2">
                          <p className="text-[10px] text-gray-500 uppercase tracking-widest">
                            {selectedStep.edits.length} Search / Replace Edit{selectedStep.edits.length !== 1 ? "s" : ""}
                          </p>
                          {selectedStep.edits.map((edit: EditPair, i: number) => (
                            <EditBlock key={i} edit={edit} idx={i} />
                          ))}
                        </div>
                      )}

                      {/* Legacy diff */}
                      {selectedStep.diff && !selectedStep.edits?.length && (
                        <div className="space-y-1">
                          <p className="text-[10px] text-gray-500 uppercase tracking-widest">Diff</p>
                          <pre className="bg-gray-950 border border-gray-700 rounded-xl p-4 text-green-300 whitespace-pre-wrap break-all leading-relaxed overflow-x-auto">
                            {selectedStep.diff}
                          </pre>
                        </div>
                      )}

                      {/* New file content */}
                      {selectedStep.action === "CREATE" && selectedStep.content && (
                        <div className="space-y-1">
                          <p className="text-[10px] text-gray-500 uppercase tracking-widest">New File Content</p>
                          <pre className="bg-gray-950 border border-gray-700 rounded-xl p-4 text-blue-200 whitespace-pre-wrap break-all leading-relaxed overflow-x-auto max-h-80">
                            {selectedStep.content}
                          </pre>
                        </div>
                      )}

                      {/* Delete */}
                      {selectedStep.action === "DELETE" && (
                        <div className="bg-red-950/30 border border-red-800/50 rounded-xl px-4 py-3">
                          <p className="text-red-400 font-semibold">⚠️ This file will be deleted</p>
                        </div>
                      )}
                    </div>
                  </>
                ) : (
                  <div className="flex-1 flex items-center justify-center text-gray-600 text-sm">
                    Select a file from the left panel
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {/* ── Footer — only shown in plan view ── */}
        {view === "plan" && !loading && !error && plan && (
          <div className="border-t border-gray-700 px-6 py-4 flex items-center gap-3 flex-shrink-0 bg-gray-900">
            <button
              onClick={() => setView("reject")}
              className="px-4 py-2.5 bg-gray-800 hover:bg-red-900/50 border border-gray-600 hover:border-red-700 text-gray-300 hover:text-red-300 text-sm font-semibold rounded-xl transition-all"
            >
              🚫 Reject
            </button>
            <div className="flex-1" />
            <button
              onClick={() => setView("refine")}
              className="px-5 py-2.5 bg-gray-700 hover:bg-blue-900/50 border border-gray-600 hover:border-blue-600 text-gray-200 hover:text-blue-300 text-sm font-semibold rounded-xl transition-all"
            >
              ✨ Refine Plan
            </button>
            <button
              onClick={handleApprove}
              disabled={submitting}
              className="px-6 py-2.5 bg-green-600 hover:bg-green-500 disabled:opacity-50 text-white text-sm font-bold rounded-xl transition-colors shadow-lg shadow-green-900/50"
            >
              {submitting ? "Approving…" : "✅ Approve & Generate Code"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

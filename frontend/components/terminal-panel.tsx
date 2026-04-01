"use client";

import { useEffect, useRef, useState } from "react";
import type { LogEntry } from "@/lib/types";

interface TerminalPanelProps {
  jobId: string;
  logs: LogEntry[];
  onStop: () => void;
  isStopped: boolean;
}

const LEVEL_COLORS: Record<string, string> = {
  INFO: "\x1b[37m",
  WARNING: "\x1b[33m",
  ERROR: "\x1b[31m",
  DEBUG: "\x1b[90m",
  STDOUT: "\x1b[32m",
  STDERR: "\x1b[91m",
};
const RESET = "\x1b[0m";

function formatLog(entry: LogEntry): string {
  const color = LEVEL_COLORS[entry.level] ?? "\x1b[37m";
  const time = new Date(entry.timestamp).toLocaleTimeString();
  return `${color}[${time}] [${entry.level}] ${entry.message}${RESET}\r\n`;
}

export function TerminalPanel({ jobId, logs, onStop, isStopped }: TerminalPanelProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const termRef = useRef<import("@xterm/xterm").Terminal | null>(null);
  const fitRef = useRef<import("@xterm/addon-fit").FitAddon | null>(null);
  const writtenCountRef = useRef(0);
  const [showConfirm, setShowConfirm] = useState(false);
  const [xtermReady, setXtermReady] = useState(false);

  // Dynamically import xterm to avoid SSR issues
  useEffect(() => {
    let disposed = false;

    async function initTerm() {
      const { Terminal } = await import("@xterm/xterm");
      const { FitAddon } = await import("@xterm/addon-fit");

      if (disposed || !containerRef.current) return;

      const term = new Terminal({
        theme: {
          background: "#1e1e2e",
          foreground: "#cdd6f4",
          cursor: "#cdd6f4",
          black: "#45475a",
          red: "#f38ba8",
          green: "#a6e3a1",
          yellow: "#f9e2af",
          blue: "#89b4fa",
          magenta: "#cba6f7",
          cyan: "#89dceb",
          white: "#bac2de",
        },
        fontFamily: "Menlo, Monaco, 'Courier New', monospace",
        fontSize: 13,
        lineHeight: 1.4,
        cursorBlink: false,
        convertEol: true,
        scrollback: 5000,
      });

      const fitAddon = new FitAddon();
      term.loadAddon(fitAddon);
      term.open(containerRef.current);
      fitAddon.fit();

      termRef.current = term;
      fitRef.current = fitAddon;
      writtenCountRef.current = 0;
      setXtermReady(true);

      term.writeln("\x1b[36m=== ARAP Terminal ===\x1b[0m");
    }

    initTerm();

    const handleResize = () => fitRef.current?.fit();
    window.addEventListener("resize", handleResize);

    return () => {
      disposed = true;
      window.removeEventListener("resize", handleResize);
      termRef.current?.dispose();
      termRef.current = null;
      fitRef.current = null;
      setXtermReady(false);
    };
  }, []);

  // Write new logs to terminal
  useEffect(() => {
    if (!xtermReady || !termRef.current) return;
    const term = termRef.current;
    const newLogs = logs.slice(writtenCountRef.current);
    for (const entry of newLogs) {
      term.write(formatLog(entry));
    }
    writtenCountRef.current = logs.length;
  }, [logs, xtermReady]);

  const handleStop = () => {
    if (showConfirm) {
      setShowConfirm(false);
      onStop();
    } else {
      setShowConfirm(true);
    }
  };

  return (
    <div className="flex flex-col h-full bg-[#1e1e2e]">
      <div className="flex items-center justify-between px-4 py-2 bg-gray-900 border-b border-gray-700">
        <span className="text-sm font-mono text-gray-400">terminal — job {jobId.slice(0, 8)}…</span>
        <div className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-green-400 inline-block" />
          <span className="text-xs text-gray-400">{logs.length} lines</span>
        </div>
      </div>

      <div ref={containerRef} className="flex-1 overflow-hidden" />

      <div className="px-4 py-3 bg-gray-900 border-t border-gray-700 flex items-center gap-3">
        {!isStopped && (
          <>
            {showConfirm ? (
              <>
                <span className="text-yellow-400 text-sm">Stop execution?</span>
                <button
                  onClick={handleStop}
                  className="px-3 py-1.5 bg-red-600 hover:bg-red-700 text-white text-xs font-semibold rounded-lg transition-colors"
                >
                  Yes, Stop
                </button>
                <button
                  onClick={() => setShowConfirm(false)}
                  className="px-3 py-1.5 bg-gray-700 hover:bg-gray-600 text-white text-xs font-semibold rounded-lg transition-colors"
                >
                  Cancel
                </button>
              </>
            ) : (
              <button
                onClick={handleStop}
                className="px-4 py-1.5 bg-red-700 hover:bg-red-600 text-white text-sm font-semibold rounded-lg transition-colors flex items-center gap-2"
              >
                🛑 Stop Execution
              </button>
            )}
          </>
        )}
        {isStopped && (
          <span className="text-gray-400 text-sm">Execution stopped</span>
        )}
      </div>
    </div>
  );
}

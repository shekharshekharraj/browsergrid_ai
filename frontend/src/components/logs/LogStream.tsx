import { useEffect, useRef } from "react";
import type { LogEntry, LogLevel } from "../../types/log";

const levelStyles: Record<LogLevel, string> = {
  INFO: "bg-blue-500/20 text-blue-400 border-blue-500/30",
  ERROR: "bg-red-500/20 text-red-400 border-red-500/30",
  WARN: "bg-amber-500/20 text-amber-400 border-amber-500/30",
};

interface LogStreamProps {
  logs: LogEntry[];
  autoScroll: boolean;
}

export function LogStream({ logs, autoScroll }: LogStreamProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (autoScroll) {
      bottomRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [logs, autoScroll]);

  if (logs.length === 0) {
    return (
      <div className="flex h-96 items-center justify-center rounded-xl border border-border bg-card text-slate-400">
        Waiting for log stream...
      </div>
    );
  }

  return (
    <div className="h-[calc(100vh-280px)] overflow-y-auto rounded-xl border border-border bg-card font-mono text-xs">
      <div className="divide-y divide-border/50">
        {logs.map((entry, index) => (
          <div
            key={`${entry.timestamp}-${index}`}
            className="flex flex-wrap items-start gap-3 px-4 py-2.5 hover:bg-slate-800/30"
          >
            <span className="shrink-0 text-slate-500">
              {new Date(entry.timestamp).toLocaleTimeString()}
            </span>
            <span
              className={`shrink-0 rounded border px-1.5 py-0.5 text-[10px] font-semibold ${
                levelStyles[entry.level] ?? levelStyles.INFO
              }`}
            >
              {entry.level}
            </span>
            <span className="shrink-0 text-primary">{entry.service}</span>
            {entry.job_id && (
              <span className="shrink-0 text-slate-500">
                [{entry.job_id.slice(0, 8)}]
              </span>
            )}
            <span className="min-w-0 flex-1 text-slate-300">
              {entry.message}
            </span>
          </div>
        ))}
      </div>
      <div ref={bottomRef} />
    </div>
  );
}

import { useCallback, useMemo, useState } from "react";
import { Trash2 } from "lucide-react";
import { Header } from "../components/layout/Header";
import { LogStream } from "../components/logs/LogStream";
import { useWebSocket } from "../hooks/useWebSocket";
import { useWorkflows } from "../hooks/useWorkflows";
import type { LogEntry, LogLevel } from "../types/log";

const MAX_LOGS = 500;

export function Logs() {
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [workflowFilter, setWorkflowFilter] = useState("");
  const [workerFilter, setWorkerFilter] = useState("");
  const [levelFilter, setLevelFilter] = useState<LogLevel | "">("");
  const { data: workflows = [] } = useWorkflows(30000);
  const handleMessage = useCallback((entry: LogEntry) => {
    setLogs((prev) => [...prev, entry].slice(-MAX_LOGS));
  }, []);

  useWebSocket("/ws/logs", handleMessage);

  const filteredLogs = useMemo(() => {
    return logs.filter((entry) => {
      if (workflowFilter && entry.job_id !== workflowFilter) {
        return false;
      }
      if (workerFilter && entry.service !== workerFilter) {
        return false;
      }
      if (levelFilter && entry.level !== levelFilter) {
        return false;
      }
      return true;
    });
  }, [logs, workflowFilter, workerFilter, levelFilter]);

  return (
    <div>
      <Header title="Logs" />

      <div className="space-y-4 p-8">
        <div className="flex flex-wrap items-end gap-4 rounded-xl border border-border bg-card p-4">
          <div className="min-w-[180px] flex-1">
            <label
              htmlFor="log-workflow-filter"
              className="mb-1 block text-xs text-slate-400"
            >
              Workflow ID
            </label>
            <select
              id="log-workflow-filter"
              value={workflowFilter}
              onChange={(e) => setWorkflowFilter(e.target.value)}
              className="w-full rounded-lg border border-border bg-slate-900 px-3 py-2 text-sm outline-none focus:border-primary"
            >
              <option value="">All workflows</option>
              {workflows.map((w) => (
                <option key={w.job_id} value={w.job_id}>
                  {w.job_id.slice(0, 12)}...
                </option>
              ))}
            </select>
          </div>

          <div className="min-w-[140px] flex-1">
            <label
              htmlFor="log-service-filter"
              className="mb-1 block text-xs text-slate-400"
            >
              Service
            </label>
            <select
              id="log-service-filter"
              value={workerFilter}
              onChange={(e) => setWorkerFilter(e.target.value)}
              className="w-full rounded-lg border border-border bg-slate-900 px-3 py-2 text-sm outline-none focus:border-primary"
            >
              <option value="">All services</option>
              <option value="worker">worker</option>
              <option value="orchestrator">orchestrator</option>
              <option value="backend">backend</option>
            </select>
          </div>

          <div className="min-w-[120px]">
            <label
              htmlFor="log-level-filter"
              className="mb-1 block text-xs text-slate-400"
            >
              Level
            </label>
            <select
              id="log-level-filter"
              value={levelFilter}
              onChange={(e) =>
                setLevelFilter(e.target.value as LogLevel | "")
              }
              className="w-full rounded-lg border border-border bg-slate-900 px-3 py-2 text-sm outline-none focus:border-primary"
            >
              <option value="">All levels</option>
              <option value="INFO">INFO</option>
              <option value="WARN">WARN</option>
              <option value="ERROR">ERROR</option>
            </select>
          </div>

          <button
            type="button"
            onClick={() => setLogs([])}
            className="flex items-center gap-2 rounded-lg border border-border bg-slate-800 px-4 py-2 text-sm text-slate-300 hover:border-red-500/50 hover:text-red-400"
          >
            <Trash2 className="h-4 w-4" />
            Clear
          </button>
        </div>

        <LogStream logs={filteredLogs} autoScroll />
      </div>
    </div>
  );
}

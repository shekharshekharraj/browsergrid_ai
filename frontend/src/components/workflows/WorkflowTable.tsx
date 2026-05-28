import type { WorkflowSummary } from "../../types/workflow";
import { StatusBadge } from "./StatusBadge";

interface WorkflowTableProps {
  workflows: WorkflowSummary[];
  loading?: boolean;
  error?: boolean;
  onSelect: (jobId: string) => void;
}

function formatTime(value: string | null) {
  if (!value) {
    return "—";
  }
  return new Date(value).toLocaleString();
}

function formatDuration(seconds: number | null) {
  if (seconds === null || seconds === undefined) {
    return "—";
  }
  return `${seconds.toFixed(1)}s`;
}

export function WorkflowTable({
  workflows,
  loading,
  error,
  onSelect,
}: WorkflowTableProps) {
  if (loading) {
    return (
      <div className="rounded-xl border border-border bg-card p-8 text-center text-slate-400">
        Loading workflows...
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-red-500/30 bg-card p-8 text-center text-red-400">
        Failed to load workflows.
      </div>
    );
  }

  if (workflows.length === 0) {
    return (
      <div className="rounded-xl border border-border bg-card p-8 text-center text-slate-400">
        No workflows yet. Submit one above.
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-xl border border-border bg-card">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-border bg-slate-900/50 text-slate-400">
            <tr>
              <th className="px-4 py-3 font-medium">Job ID</th>
              <th className="px-4 py-3 font-medium">Type</th>
              <th className="px-4 py-3 font-medium">Status</th>
              <th className="px-4 py-3 font-medium">URL</th>
              <th className="px-4 py-3 font-medium">Started</th>
              <th className="px-4 py-3 font-medium">Duration</th>
            </tr>
          </thead>
          <tbody>
            {workflows.map((workflow) => (
              <tr
                key={workflow.job_id}
                onClick={() => onSelect(workflow.job_id)}
                className="cursor-pointer border-b border-border/50 transition hover:bg-slate-700/30"
              >
                <td className="px-4 py-3 font-mono text-xs text-primary">
                  {workflow.job_id.slice(0, 8)}...
                </td>
                <td className="px-4 py-3 text-slate-300">
                  {workflow.workflow_type}
                </td>
                <td className="px-4 py-3">
                  <StatusBadge status={workflow.status} />
                </td>
                <td className="max-w-xs truncate px-4 py-3 text-slate-400">
                  {workflow.url}
                </td>
                <td className="px-4 py-3 text-slate-400">
                  {formatTime(workflow.created_at)}
                </td>
                <td className="px-4 py-3 text-slate-300">
                  {formatDuration(workflow.duration_seconds)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

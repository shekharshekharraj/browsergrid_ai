import { CheckCircle2, Circle, Loader2, X, XCircle } from "lucide-react";
import { useWorkflow } from "../../hooks/useWorkflows";
import { StatusBadge } from "./StatusBadge";
import type { WorkflowNode } from "../../types/workflow";

interface WorkflowDetailProps {
  jobId: string | null;
  onClose: () => void;
}

function NodeIcon({ status }: { status: WorkflowNode["status"] }) {
  if (status === "completed") {
    return <CheckCircle2 className="h-4 w-4 text-green-500" />;
  }
  if (status === "failed") {
    return <XCircle className="h-4 w-4 text-red-500" />;
  }
  if (status === "in_progress") {
    return <Loader2 className="h-4 w-4 animate-spin text-blue-400" />;
  }
  return <Circle className="h-4 w-4 text-slate-500" />;
}

function formatTime(value: string | null) {
  if (!value) {
    return "—";
  }
  return new Date(value).toLocaleString();
}

export function WorkflowDetail({ jobId, onClose }: WorkflowDetailProps) {
  const { data, isLoading, isError } = useWorkflow(jobId);

  if (!jobId) {
    return null;
  }

  return (
    <>
      <div
        className="fixed inset-0 z-40 bg-black/50"
        onClick={onClose}
        aria-hidden
      />
      <aside className="fixed right-0 top-0 z-50 flex h-full w-full max-w-md flex-col border-l border-border bg-card shadow-xl">
        <div className="flex items-center justify-between border-b border-border px-6 py-4">
          <h3 className="text-lg font-semibold">Workflow Detail</h3>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close workflow detail"
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-700 hover:text-slate-100"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-5">
          {isLoading && (
            <p className="text-slate-400">Loading workflow details...</p>
          )}
          {isError && (
            <p className="text-red-400">Failed to load workflow details.</p>
          )}
          {data && (
            <div className="space-y-5">
              <div>
                <p className="text-xs text-slate-400">Job ID</p>
                <p className="mt-1 break-all font-mono text-sm text-primary">
                  {data.job_id}
                </p>
              </div>

              <div className="flex items-center gap-3">
                <p className="text-xs text-slate-400">Status</p>
                <StatusBadge status={data.status} />
              </div>

              <div>
                <p className="text-xs text-slate-400">URL</p>
                <p className="mt-1 break-all text-sm text-slate-200">
                  {data.url}
                </p>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <p className="text-xs text-slate-400">Submitted</p>
                  <p className="mt-1 text-sm">{formatTime(data.created_at)}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-400">Completed</p>
                  <p className="mt-1 text-sm">{formatTime(data.completed_at)}</p>
                </div>
              </div>

              <div>
                <p className="text-xs text-slate-400">Duration</p>
                <p className="mt-1 text-sm">
                  {data.duration_seconds !== null
                    ? `${data.duration_seconds.toFixed(1)}s`
                    : "—"}
                </p>
              </div>

              <div>
                <p className="mb-3 text-xs text-slate-400">
                  LangGraph Node Execution
                </p>
                <ul className="space-y-2">
                  {data.nodes.map((node) => (
                    <li
                      key={node.name}
                      className="flex items-center gap-3 rounded-lg border border-border bg-slate-900/50 px-3 py-2"
                    >
                      <NodeIcon status={node.status} />
                      <span className="text-sm text-slate-200">{node.name}</span>
                      <span className="ml-auto text-xs capitalize text-slate-400">
                        {node.status.replace("_", " ")}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>

              {data.result && (
                <div>
                  <p className="mb-2 text-xs text-slate-400">
                    Extracted Result Preview
                  </p>
                  <div className="rounded-lg border border-border bg-slate-900 p-3 text-sm">
                    <p className="font-medium text-slate-200">
                      {data.result.page_title || "Untitled"}
                    </p>
                    <p className="mt-2 line-clamp-6 text-slate-400">
                      {data.result.page_content || "No content extracted."}
                    </p>
                  </div>
                </div>
              )}

              {data.error && (
                <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3">
                  <p className="text-xs text-red-400">Error</p>
                  <p className="mt-1 text-sm text-red-300">{data.error}</p>
                </div>
              )}

              {data.status === "failed" && data.failure_analysis && (
                <div className="space-y-3 rounded-lg border border-red-500/30 bg-slate-900/50 p-4">
                  <p className="text-sm font-medium text-slate-200">
                    Failure Analysis
                  </p>
                  <div>
                    <p className="text-xs text-red-400">Root Cause</p>
                    <p className="mt-1 text-sm font-medium text-red-300">
                      {data.failure_analysis.root_cause}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-slate-400">What Happened</p>
                    <p className="mt-1 text-sm text-slate-300">
                      {data.failure_analysis.what_happened}
                    </p>
                  </div>
                  <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3">
                    <p className="text-xs text-amber-400">Suggested Fix</p>
                    <p className="mt-1 text-sm text-amber-200">
                      {data.failure_analysis.suggested_fix}
                    </p>
                  </div>
                  <span className="inline-flex rounded-full border border-border bg-slate-800 px-2.5 py-1 text-xs text-slate-300">
                    Confidence: {data.failure_analysis.confidence_score}%
                  </span>
                </div>
              )}
            </div>
          )}
        </div>
      </aside>
    </>
  );
}

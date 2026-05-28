import { useEffect } from "react";
import {
  Activity,
  CheckCircle2,
  Clock,
  Users,
} from "lucide-react";
import { LlmUsagePanel } from "../components/dashboard/LlmUsagePanel";
import { QueueChart } from "../components/dashboard/QueueChart";
import { StatCard } from "../components/dashboard/StatCard";
import { WorkflowChart } from "../components/dashboard/WorkflowChart";
import { Header } from "../components/layout/Header";
import { StatusBadge } from "../components/workflows/StatusBadge";
import { WorkerCard } from "../components/workers/WorkerCard";
import { useHealth, useWorkflows } from "../hooks/useWorkflows";
import { useWorkers } from "../hooks/useWorkers";
import { useAppStore } from "../store/useAppStore";

function isToday(iso: string | null) {
  if (!iso) {
    return false;
  }
  const date = new Date(iso);
  const now = new Date();
  return (
    date.getFullYear() === now.getFullYear() &&
    date.getMonth() === now.getMonth() &&
    date.getDate() === now.getDate()
  );
}

export function Dashboard() {
  const {
    data: workflows = [],
    isLoading: workflowsLoading,
    isError: workflowsError,
    refetch: refetchWorkflows,
    isFetching,
  } = useWorkflows(10000);
  const { data: health, refetch: refetchHealth } = useHealth();
  const { data: workers = [], isLoading: workersLoading } = useWorkers(10000);
  const appendQueueDepth = useAppStore((s) => s.appendQueueDepth);
  const setSystemOnline = useAppStore((s) => s.setSystemOnline);

  useEffect(() => {
    if (health) {
      setSystemOnline(health.status === "ok");
      appendQueueDepth(health.queue_depth);
    }
  }, [health, appendQueueDepth, setSystemOnline]);

  const todayWorkflows = workflows.filter((w) => isToday(w.created_at));
  const terminal = workflows.filter((w) =>
    ["completed", "failed"].includes(w.status),
  );
  const completed = terminal.filter((w) => w.status === "completed");
  const successRate =
    terminal.length > 0
      ? ((completed.length / terminal.length) * 100).toFixed(1)
      : "0.0";
  const durations = workflows
    .map((w) => w.duration_seconds)
    .filter((d): d is number => d !== null && d !== undefined);
  const avgDuration =
    durations.length > 0
      ? (durations.reduce((a, b) => a + b, 0) / durations.length).toFixed(1)
      : "0.0";

  const handleRefresh = () => {
    refetchWorkflows();
    refetchHealth();
  };

  return (
    <div>
      <Header
        title="Dashboard"
        onRefresh={handleRefresh}
        isRefreshing={isFetching}
      />

      <div className="space-y-6 p-8">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            label="Total Workflows Today"
            value={String(todayWorkflows.length)}
            icon={Activity}
            loading={workflowsLoading}
          />
          <StatCard
            label="Active Workers"
            value={String(health?.active_workers ?? workers.length)}
            icon={Users}
            loading={workflowsLoading}
          />
          <StatCard
            label="Success Rate"
            value={`${successRate}%`}
            icon={CheckCircle2}
            loading={workflowsLoading}
          />
          <StatCard
            label="Average Duration"
            value={`${avgDuration}s`}
            icon={Clock}
            loading={workflowsLoading}
          />
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <WorkflowChart workflows={workflows} loading={workflowsLoading} />
          <QueueChart loading={!health} />
        </div>

        <LlmUsagePanel />

        <div className="grid gap-6 xl:grid-cols-3">
          <div className="xl:col-span-2">
            <h3 className="mb-3 text-sm font-medium text-slate-300">
              Recent Workflows
            </h3>
            {workflowsError ? (
              <div className="rounded-xl border border-red-500/30 bg-card p-6 text-red-400">
                Failed to load workflows.
              </div>
            ) : (
              <div className="overflow-hidden rounded-xl border border-border bg-card">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-border bg-slate-900/50 text-slate-400">
                    <tr>
                      <th className="px-4 py-3">Job ID</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3">URL</th>
                      <th className="px-4 py-3">Duration</th>
                    </tr>
                  </thead>
                  <tbody>
                    {workflows.slice(0, 10).map((workflow) => (
                      <tr
                        key={workflow.job_id}
                        className="border-b border-border/50"
                      >
                        <td className="px-4 py-3 font-mono text-xs text-primary">
                          {workflow.job_id.slice(0, 8)}...
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge status={workflow.status} />
                        </td>
                        <td className="max-w-xs truncate px-4 py-3 text-slate-400">
                          {workflow.url}
                        </td>
                        <td className="px-4 py-3 text-slate-300">
                          {workflow.duration_seconds !== null
                            ? `${workflow.duration_seconds.toFixed(1)}s`
                            : "—"}
                        </td>
                      </tr>
                    ))}
                    {!workflowsLoading && workflows.length === 0 && (
                      <tr>
                        <td
                          colSpan={4}
                          className="px-4 py-8 text-center text-slate-400"
                        >
                          No workflows yet
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div>
            <h3 className="mb-3 text-sm font-medium text-slate-300">
              Worker Status
            </h3>
            {workersLoading ? (
              <p className="text-slate-400">Loading workers...</p>
            ) : workers.length === 0 ? (
              <div className="rounded-xl border border-border bg-card p-6 text-center text-slate-400">
                No active workers
              </div>
            ) : (
              <div className="space-y-4">
                {workers.map((worker) => (
                  <WorkerCard key={worker.worker_id} worker={worker} />
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

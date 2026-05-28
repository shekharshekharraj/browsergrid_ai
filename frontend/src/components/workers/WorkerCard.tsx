import type { WorkerInfo } from "../../types/worker";

interface WorkerCardProps {
  worker: WorkerInfo;
}

function UsageBar({ label, value }: { label: string; value: number }) {
  const clamped = Math.min(100, Math.max(0, value));
  return (
    <div>
      <div className="mb-1 flex justify-between text-xs text-slate-400">
        <span>{label}</span>
        <span>{clamped.toFixed(0)}%</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-slate-900">
        <div
          className="h-full rounded-full bg-primary transition-all"
          style={{ width: `${clamped}%` }}
        />
      </div>
    </div>
  );
}

export function WorkerCard({ worker }: WorkerCardProps) {
  const isActive = worker.status === "active";

  return (
    <div className="rounded-xl border border-border bg-card p-5">
      <div className="flex items-center justify-between">
        <h3 className="font-mono text-sm font-medium text-slate-100">
          {worker.worker_id}
        </h3>
        <div className="flex items-center gap-2 text-xs text-slate-400">
          <span
            className={`h-2 w-2 rounded-full ${
              isActive ? "bg-green-500" : "bg-red-500"
            }`}
          />
          {isActive ? "Active" : "Inactive"}
        </div>
      </div>

      <div className="mt-4 space-y-3 text-sm">
        <div>
          <p className="text-xs text-slate-400">Current Job</p>
          <p className="mt-1 font-mono text-xs text-primary">
            {worker.current_job ?? "Idle"}
          </p>
        </div>
        <div>
          <p className="text-xs text-slate-400">Jobs Completed</p>
          <p className="mt-1 text-slate-200">{worker.jobs_completed}</p>
        </div>
        <div>
          <p className="text-xs text-slate-400">Last Heartbeat</p>
          <p className="mt-1 text-xs text-slate-300">
            {new Date(worker.last_heartbeat).toLocaleString()}
          </p>
        </div>
      </div>

      <div className="mt-5 space-y-3">
        <UsageBar label="CPU" value={worker.cpu_percent} />
        <UsageBar label="Memory" value={worker.memory_percent} />
      </div>
    </div>
  );
}

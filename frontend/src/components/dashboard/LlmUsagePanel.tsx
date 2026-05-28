import { useLlmUsage } from "../../hooks/useLlmUsage";

export function LlmUsagePanel() {
  const { data, isLoading, isError } = useLlmUsage();

  if (isLoading) {
    return (
      <div className="rounded-xl border border-border bg-card p-5 text-sm text-slate-400">
        Loading LLM usage...
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="rounded-xl border border-border bg-card p-5 text-sm text-slate-400">
        LLM usage unavailable
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-border bg-card p-5">
      <h3 className="mb-4 text-sm font-medium text-slate-300">
        LLM Usage Today
      </h3>
      <div className="grid grid-cols-2 gap-4 text-sm md:grid-cols-4">
        <div>
          <p className="text-xs text-slate-400">Total Calls</p>
          <p className="mt-1 text-lg font-semibold text-slate-100">
            {data.total_calls}
          </p>
        </div>
        <div>
          <p className="text-xs text-slate-400">Fast / Pro routes</p>
          <p className="mt-1 text-lg font-semibold text-primary">
            {data.flash_calls} / {data.pro_calls}
          </p>
        </div>
        <div>
          <p className="text-xs text-slate-400">Est. Cost</p>
          <p className="mt-1 text-lg font-semibold text-slate-100">
            ${data.total_cost_usd.toFixed(4)}
          </p>
        </div>
        <div>
          <p className="text-xs text-slate-400">Avg Latency</p>
          <p className="mt-1 text-lg font-semibold text-slate-100">
            {data.avg_latency_ms}ms
          </p>
        </div>
      </div>
    </div>
  );
}

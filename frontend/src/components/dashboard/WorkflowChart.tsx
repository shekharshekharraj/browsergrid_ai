import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { WorkflowSummary } from "../../types/workflow";

interface WorkflowChartProps {
  workflows: WorkflowSummary[];
  loading?: boolean;
}

function buildChartData(workflows: WorkflowSummary[]) {
  const buckets = new Map<string, number>();

  for (const workflow of workflows) {
    if (!workflow.created_at) {
      continue;
    }
    const date = new Date(workflow.created_at);
    const key = `${date.getHours().toString().padStart(2, "0")}:00`;
    buckets.set(key, (buckets.get(key) ?? 0) + 1);
  }

  return Array.from(buckets.entries())
    .map(([time, count]) => ({ time, count }))
    .sort((a, b) => a.time.localeCompare(b.time));
}

export function WorkflowChart({ workflows, loading }: WorkflowChartProps) {
  const data = buildChartData(workflows);

  return (
    <div className="rounded-xl border border-border bg-card p-5">
      <h3 className="mb-4 text-sm font-medium text-slate-300">
        Workflow Submissions Over Time
      </h3>
      {loading ? (
        <div className="flex h-64 items-center justify-center text-slate-400">
          Loading chart...
        </div>
      ) : data.length === 0 ? (
        <div className="flex h-64 items-center justify-center text-slate-400">
          No workflow data yet
        </div>
      ) : (
        <ResponsiveContainer width="100%" height={260}>
          <LineChart data={data}>
            <CartesianGrid stroke="#334155" strokeDasharray="3 3" />
            <XAxis dataKey="time" stroke="#94a3b8" fontSize={12} />
            <YAxis stroke="#94a3b8" fontSize={12} allowDecimals={false} />
            <Tooltip
              contentStyle={{
                backgroundColor: "#1e293b",
                border: "1px solid #334155",
                borderRadius: "8px",
              }}
            />
            <Line
              type="monotone"
              dataKey="count"
              stroke="#14b8a6"
              strokeWidth={2}
              dot={{ fill: "#14b8a6", r: 3 }}
            />
          </LineChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}

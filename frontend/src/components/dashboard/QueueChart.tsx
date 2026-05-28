import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useAppStore } from "../../store/useAppStore";

interface QueueChartProps {
  loading?: boolean;
}

export function QueueChart({ loading }: QueueChartProps) {
  const history = useAppStore((s) => s.queueDepthHistory);

  return (
    <div className="rounded-xl border border-border bg-card p-5">
      <h3 className="mb-4 text-sm font-medium text-slate-300">
        Queue Depth Over Time
      </h3>
      {loading ? (
        <div className="flex h-64 items-center justify-center text-slate-400">
          Loading chart...
        </div>
      ) : history.length === 0 ? (
        <div className="flex h-64 items-center justify-center text-slate-400">
          Waiting for queue samples...
        </div>
      ) : (
        <ResponsiveContainer width="100%" height={260}>
          <AreaChart data={history}>
            <defs>
              <linearGradient id="queueGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#14b8a6" stopOpacity={0.4} />
                <stop offset="95%" stopColor="#14b8a6" stopOpacity={0} />
              </linearGradient>
            </defs>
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
            <Area
              type="monotone"
              dataKey="depth"
              stroke="#14b8a6"
              fill="url(#queueGradient)"
              strokeWidth={2}
            />
          </AreaChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}

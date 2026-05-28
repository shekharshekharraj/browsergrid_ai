import { RefreshCw } from "lucide-react";
import { useAppStore } from "../../store/useAppStore";

interface HeaderProps {
  title: string;
  onRefresh?: () => void;
  isRefreshing?: boolean;
}

export function Header({ title, onRefresh, isRefreshing }: HeaderProps) {
  const systemOnline = useAppStore((s) => s.systemOnline);

  return (
    <header className="flex items-center justify-between border-b border-border bg-card/50 px-8 py-4 backdrop-blur">
      <h2 className="text-xl font-semibold text-slate-100">{title}</h2>

      <div className="flex items-center gap-4">
        <a
          href={
            import.meta.env.VITE_LANGFUSE_HOST ||
            "https://cloud.langfuse.com"
          }
          target="_blank"
          rel="noopener noreferrer"
          className="rounded-lg border border-border bg-slate-800 px-3 py-2 text-sm text-slate-300 transition hover:border-primary/50 hover:text-primary"
        >
          LLM Traces →
        </a>
        <div className="flex items-center gap-2 text-sm">
          <span
            className={`h-2.5 w-2.5 rounded-full ${
              systemOnline ? "bg-green-500" : "bg-red-500"
            }`}
          />
          <span className="text-slate-400">
            {systemOnline ? "System Online" : "System Offline"}
          </span>
        </div>

        {onRefresh && (
          <button
            type="button"
            onClick={onRefresh}
            disabled={isRefreshing}
            className="flex items-center gap-2 rounded-lg border border-border bg-slate-800 px-3 py-2 text-sm text-slate-300 transition hover:border-primary/50 hover:text-primary disabled:opacity-50"
          >
            <RefreshCw
              className={`h-4 w-4 ${isRefreshing ? "animate-spin" : ""}`}
            />
            Refresh
          </button>
        )}
      </div>
    </header>
  );
}

import { Header } from "../components/layout/Header";
import { WorkerCard } from "../components/workers/WorkerCard";
import { useWorkers } from "../hooks/useWorkers";

export function Workers() {
  const {
    data: workers = [],
    isLoading,
    isError,
    refetch,
    isFetching,
  } = useWorkers(10000);

  return (
    <div>
      <Header
        title="Workers"
        onRefresh={() => refetch()}
        isRefreshing={isFetching}
      />

      <div className="p-8">
        {isLoading && (
          <p className="text-slate-400">Loading workers...</p>
        )}
        {isError && (
          <div className="rounded-xl border border-red-500/30 bg-card p-8 text-center text-red-400">
            Failed to load workers.
          </div>
        )}
        {!isLoading && !isError && workers.length === 0 && (
          <div className="rounded-xl border border-border bg-card p-8 text-center text-slate-400">
            No active workers detected.
          </div>
        )}
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {workers.map((worker) => (
            <WorkerCard key={worker.worker_id} worker={worker} />
          ))}
        </div>
      </div>
    </div>
  );
}

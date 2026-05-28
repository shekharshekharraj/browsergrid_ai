import { useState } from "react";
import { Header } from "../components/layout/Header";
import { WorkflowDetail } from "../components/workflows/WorkflowDetail";
import { WorkflowForm } from "../components/workflows/WorkflowForm";
import { WorkflowTable } from "../components/workflows/WorkflowTable";
import { useWorkflows } from "../hooks/useWorkflows";

export function Workflows() {
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);
  const {
    data: workflows = [],
    isLoading,
    isError,
    refetch,
    isFetching,
  } = useWorkflows(5000);

  return (
    <div>
      <Header
        title="Workflows"
        onRefresh={() => refetch()}
        isRefreshing={isFetching}
      />

      <div className="space-y-6 p-8">
        <WorkflowForm />
        <WorkflowTable
          workflows={workflows}
          loading={isLoading}
          error={isError}
          onSelect={setSelectedJobId}
        />
      </div>

      <WorkflowDetail
        jobId={selectedJobId}
        onClose={() => setSelectedJobId(null)}
      />
    </div>
  );
}
